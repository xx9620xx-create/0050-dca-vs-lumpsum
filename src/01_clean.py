"""
01_clean.py — 把 data/raw/ 的原始檔整理成分析用資料表（只讀原始檔，不修改）

輸出：
  data/processed/daily_tr.csv   每個交易日一列：分割調整後價格、含息還原報酬指數 tr
  data/processed/monthly.csv    每月一列：月初/月中/月底價格與 tr、當月股利、銀行利率、CPI
  data/processed/raw_manifest.csv  每個原始檔的 SHA-256（資料快照用）

執行方式（在 repo 根目錄）：
  python src/01_clean.py

假設（寫進報告）：
  1. 不計交易成本與股利稅；股利於除息日以當日收盤價再投入。
  2. 2025-06-18 以前的價格與股利都除以分割比例 4，與分割後股數一致。
  3. 銀行利率為當月五大銀行的簡單平均（年利率 %）：2008-11 起為台銀、土銀、合庫、一銀、華銀；
     之前為台銀、彰銀、合庫、一銀、華銀（央行於 2008-11 調整五大銀行名單）。
"""

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

# ---- 檔名設定：如果你們 raw/ 裡的檔名不同，只改這裡 ----
FILES = {
    "price": ["個股日成交資訊_2003.csv",   # 2003-06 ~ 2016-09
              "個股日成交資訊.csv"],        # 2016-10 ~ 2026-10
    "dividend": ["0050除權息資料.csv"],      # 證交所格式（2017-02 起）
    "dividend_wantgoo": "0050除權息資料.xlsx",  # 玩股網（2024-01-07 已更正為 01-17）；只取 WANTGOO_BEFORE 之前的除息
    "split": "twse_0050_split_reference.csv",
    "rate": "a13rate.xls",      # 央行五大銀行利率（內容其實是 xlsx 格式）
    "cpi": "cpispl.xls",        # 主計總處 CPI 銜接表（110 年 = 100）
}
# 央行定義的五大銀行在 2008-11 改組：之前是彰銀，之後由土銀取代（見利率檔附註）
FIVE_BANKS = ["台銀", "土銀", "合庫", "一銀", "華銀"]
BANK_SWITCH = pd.Period("2008-11", freq="M")   # 此月起用土銀，之前用彰銀
# 利率檔欄位位置（第 0 欄為年月）：活儲機動=4、一年期定存固定=13、一年期定存機動=14
WANTGOO_BEFORE = "2016-10-01"   # 證交所除息檔未涵蓋的期間才用玩股網資料
RATE_COLS = {"rate_savings": 4, "rate_1y_fixed": 13, "rate_1y_float": 14}


def roc_yyymm_to_period(s: str) -> pd.Period:
    """'10510' -> 2016-10"""
    s = str(s).strip()
    return pd.Period(year=int(s[:-2]) + 1911, month=int(s[-2:]), freq="M")


def load_prices() -> pd.DataFrame:
    df = pd.concat([pd.read_csv(RAW / f, parse_dates=["日期"]) for f in FILES["price"]])
    df = df.rename(columns={"日期": "date", "收盤價": "close", "漲跌幅": "chg"})
    df = df[["date", "close", "chg"]].sort_values("date").reset_index(drop=True)
    assert df["date"].is_unique, "日成交資料有重複日期（檔案期間重疊？）"
    assert df["close"].notna().all() and (df["close"] > 0).all(), "收盤價有缺值或非正數"
    return df


def implied_event_dates(px: pd.DataFrame) -> set:
    """證交所的漲跌是對「參考價」計算；收盤價差 ≠ 漲跌 的日子就是除息或分割日。"""
    gap = (px["close"].diff().round(2) - px["chg"]).abs()
    return set(px.loc[gap > 0.011, "date"])


def load_split() -> tuple[pd.Timestamp, float]:
    sp = pd.read_csv(RAW / FILES["split"]).dropna(how="all")
    assert len(sp) == 1, "預期只有一次分割"
    return pd.Timestamp(sp["西元日期"].iloc[0]), float(sp["分割比例"].iloc[0])


def load_dividends() -> pd.DataFrame:
    dv = pd.concat([pd.read_csv(RAW / f, parse_dates=["日期"]) for f in FILES["dividend"]])
    dv = dv[dv["股票代碼"].astype(str).str.lstrip("0") == "50"].drop_duplicates("日期")
    dv = dv[dv["權/息"] == "息"].rename(columns={"日期": "date", "權息值": "div",
                                             "除權息前收盤價": "pre_close"})
    dv = dv[["date", "div", "pre_close"]].assign(source="twse")

    # 玩股網：2005-2016 的除息（證交所檔未涵蓋）。只取研究需要的欄位與期間。
    w = pd.read_excel(RAW / FILES["dividend_wantgoo"])
    w = w[pd.to_numeric(w["股利"], errors="coerce").notna()]
    w = pd.DataFrame({"date": pd.to_datetime(w["除息日"]), "div": w["股利"].astype(float),
                      "pre_close": w["除息前股價"].astype(float), "source": "wantgoo"})
    # 交叉驗證：重疊期間（2017 起）玩股網與證交所的除息日、股利必須完全一致
    later = w[w["date"] >= WANTGOO_BEFORE].set_index("date")["div"].sort_index()
    twse = dv.set_index("date")["div"].sort_index()
    assert later.index.equals(twse.index), \
        f"兩來源除息日不一致：玩股網獨有 {sorted(set(later.index) - set(twse.index))}，" \
        f"證交所獨有 {sorted(set(twse.index) - set(later.index))}"
    assert (later - twse).abs().max() < 1e-9, "兩來源股利金額不一致"
    w = w[w["date"] < WANTGOO_BEFORE]
    return pd.concat([w, dv]).sort_values("date").reset_index(drop=True)


def build_daily(px, dv, split_date, ratio) -> pd.DataFrame:
    d = px.copy()
    pre = d["date"] < split_date
    d["close_adj"] = np.where(pre, d["close"] / ratio, d["close"])

    dv = dv.copy()
    dv["div_adj"] = np.where(dv["date"] < split_date, dv["div"] / ratio, dv["div"])
    missing = set(dv["date"]) - set(d["date"])
    assert not missing, f"除息日不在交易日資料中：{missing}"
    d = d.merge(dv[["date", "div_adj"]], on="date", how="left").fillna({"div_adj": 0.0})

    # 含息還原：tr_t = tr_{t-1} * (P_t + D_t) / P_{t-1}，起點 = 1
    gross = (d["close_adj"] + d["div_adj"]) / d["close_adj"].shift(1)
    d["tr"] = gross.fillna(1.0).cumprod()
    return d


def load_rates() -> pd.DataFrame:
    sheets = pd.read_excel(RAW / FILES["rate"], sheet_name=FIVE_BANKS + ["彰銀"], header=None,
                           engine="openpyxl")
    parts = []
    for bank, df in sheets.items():
        df = df[df[0].astype(str).str.fullmatch(r"\d{5}")]
        out = pd.DataFrame({"month": df[0].map(roc_yyymm_to_period)})
        for name, col in RATE_COLS.items():
            out[name] = pd.to_numeric(df[col], errors="coerce").values
        out["bank"] = bank
        if bank == "土銀":
            out = out[out["month"] >= BANK_SWITCH]
        if bank == "彰銀":
            out = out[out["month"] < BANK_SWITCH]
        parts.append(out)
    r = pd.concat(parts)
    # 五大銀行平均；只在五家都有資料的月份計算
    g = r.groupby("month")
    avg = g[list(RATE_COLS)].mean()
    avg[g[list(RATE_COLS)].count().min(axis=1) < len(FIVE_BANKS)] = np.nan
    return avg


def load_cpi() -> pd.Series:
    c = pd.read_excel(RAW / FILES["cpi"], sheet_name="CPI", header=None)
    c = c[pd.to_numeric(c[0], errors="coerce").notna()]  # 只留民國年那幾列
    rows = []
    for _, r in c.iterrows():
        for m in range(1, 13):
            v = pd.to_numeric(r[m], errors="coerce")
            if pd.notna(v):
                rows.append((pd.Period(year=int(r[0]) + 1911, month=m, freq="M"), float(v)))
    return pd.Series(dict(rows), name="cpi").sort_index()


def build_monthly(d, rates, cpi) -> pd.DataFrame:
    d = d.assign(month=d["date"].dt.to_period("M"))
    g = d.groupby("month")
    first = g.first()
    last = g.last()
    # 月中：當月 15 日（含）以後的第一個交易日，用於扣款日敏感度分析
    mid = d[d["date"].dt.day >= 15].groupby("month").first()

    m = pd.DataFrame({
        "first_date": first["date"].dt.date,
        "close_first": first["close_adj"],
        "tr_first": first["tr"],
        "mid_date": mid["date"].dt.date,
        "close_mid": mid["close_adj"],
        "tr_mid": mid["tr"],
        "last_date": last["date"].dt.date,
        "close_last": last["close_adj"],
        "tr_last": last["tr"],
        "div_adj": g["div_adj"].sum(),
        "n_days": g.size(),
    })
    m = m.join(rates, how="left").join(cpi, how="left")
    for col in RATE_COLS:
        m[col.replace("rate", "rmonthly")] = m[col] / 100 / 12   # 年利率% -> 月利率
    m.index.name = "month"
    return m


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    px = load_prices()
    split_date, ratio = load_split()
    dv = load_dividends()

    # 檢查：除息資料的「除權息前收盤價」= 日成交資料前一交易日收盤
    # 玩股網資料改做合理性檢查：扣除股利後，除息日漲跌不應超過當時的漲跌幅限制 7%
    for _, r in dv.iterrows():
        prev = px.loc[px["date"] < r["date"], "close"].iloc[-1]
        if r["source"] == "twse":
            assert abs(prev - r["pre_close"]) < 1e-6, f"{r['date'].date()} 除息前收盤不一致"
        else:
            today = px.loc[px["date"] == r["date"], "close"]
            assert len(today) == 1, f"{r['date'].date()} 不是交易日"
            ret = (today.iloc[0] + r["div"]) / prev - 1
            assert abs(ret) <= 0.07 + 1e-9, f"{r['date'].date()} 含息漲跌 {ret:.2%} 超過 7%，股利可疑"

    # 檢查：價格資料推算出的每個除息日，都要在除息資料裡，否則含息報酬會漏算股利
    missing = sorted(implied_event_dates(px) - set(dv["date"]) - {split_date})
    if missing:
        raise SystemExit("停止：以下日期價格有除息跡象，但除息資料沒有這筆，請補下載：\n  "
                         + "\n  ".join(str(x.date()) for x in missing))

    daily = build_daily(px, dv, split_date, ratio)
    monthly = build_monthly(daily, load_rates(), load_cpi())

    daily.to_csv(OUT / "daily_tr.csv", index=False)
    monthly.to_csv(OUT / "monthly.csv")
    pd.DataFrame([{"file": f, "bytes": (RAW / f).stat().st_size, "sha256": sha256(RAW / f)}
                  for v in FILES.values() for f in ([v] if isinstance(v, str) else v)]).to_csv(OUT / "raw_manifest.csv", index=False)

    # ---- 品質報告 ----
    print(f"日資料：{len(px)} 列，{px['date'].min().date()} ~ {px['date'].max().date()}")
    print(f"除息：{len(dv)} 次；分割：{split_date.date()} 1 拆 {ratio:g}")
    print(f"月資料：{len(monthly)} 個月，{monthly.index.min()} ~ {monthly.index.max()}")
    full = pd.period_range(monthly.index.min(), monthly.index.max(), freq="M")
    print("缺漏月份：", list(full.difference(monthly.index)) or "無")
    print("各欄缺值：", monthly.isna().sum()[lambda s: s > 0].to_dict() or "無")
    print(f"期間價格報酬 {monthly['close_last'].iloc[-1] / monthly['close_first'].iloc[0] - 1:.2%}，"
          f"含息報酬 {monthly['tr_last'].iloc[-1] / monthly['tr_first'].iloc[0] - 1:.2%}")


if __name__ == "__main__":
    main()
