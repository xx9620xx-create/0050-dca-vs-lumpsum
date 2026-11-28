"""
02_backtest.py — 核心問題：2016-10 ~ 2026-10 的 LS、DCA、E、全部存銀行

在 repo 根目錄執行（需先跑 01_clean.py）：
    python src/02_backtest.py

輸入：data/processed/monthly.csv、daily_tr.csv
輸出：results/backtest_core.csv        四種策略的期末資產與指標（主分析）
      results/decomposition_core.csv   D、D曝險、D分批
      results/sensitivity_core.csv     扣款日（月初/月中）× 利率（活儲/一年期定存機動）
      results/paths_core.csv           每月資產路徑（畫圖用）

規則（見 docs/spec_backtest.md）：
  - 第 t 個月（t = 0..n）的「月初」= 當月第一個交易日收盤；以含息報酬指數 tr 計價
  - DCA：t = 0..n-1 每月月初投入 P/n；LS：t = 0 全部投入；
    E：t = 0 投入 w×P，w = DCA 的平均曝險（以投入本金計）；BANK：全部存銀行
  - 現金在第 t 個月月初到 t+1 月初之間，以第 t 個月的月利率計息（主分析：活儲）
  - 結算：第 n 個月月初；不計交易成本與稅
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RES = ROOT / "results"

PRINCIPAL = 12_000_000
N_MONTHS = 120
CORE_START = "2016-10"
STRATS = ["LS", "DCA", "E", "BANK"]


# ---------- 核心函式（可重複用在任何起點，滾動視窗也用它） ----------
def dca_exposure(n: int) -> float:
    """DCA 平均曝險：持有期間每月「已投入本金 / 總本金」的平均 = (n+1)/(2n)"""
    return float(np.mean(np.arange(1, n + 1) / n))


def simulate(prices, rates, n=N_MONTHS, principal=PRINCIPAL):
    """
    prices：長度 n+1，第 t 個月買進／估值用的價格（含息指數）
    rates ：長度 n，第 t 個月的月利率（小數）
    回傳每種策略長度 n+1 的資產路徑（各月月初、投入後）
    """
    prices = np.asarray(prices, float)
    rates = np.asarray(rates, float)
    assert len(prices) == n + 1 and len(rates) == n
    w = dca_exposure(n)
    plan = {
        "LS":   np.r_[principal, np.zeros(n - 1)],
        "DCA":  np.full(n, principal / n),
        "E":    np.r_[w * principal, np.zeros(n - 1)],
        "BANK": np.zeros(n),
    }
    paths = {}
    for s, buy in plan.items():
        units, cash, v = 0.0, float(principal), []
        for t in range(n + 1):
            if t > 0:
                cash *= 1 + rates[t - 1]          # 上個月的利息
            if t < n:
                units += buy[t] / prices[t]
                cash -= buy[t]
            v.append(units * prices[t] + cash)
        paths[s] = np.array(v)
    return paths


def decompose(final: dict, principal=PRINCIPAL) -> dict:
    return {
        "D": (final["DCA"] - final["LS"]) / principal,
        "D_exposure": (final["E"] - final["LS"]) / principal,
        "D_batch": (final["DCA"] - final["E"]) / principal,
    }


def irr_monthly(flows) -> float:
    """現金流（月）的內部報酬率，二分法求解；回傳年化值"""
    flows = np.asarray(flows, float)
    t = np.arange(len(flows))
    npv = lambda r: np.sum(flows / (1 + r) ** t)
    lo, hi = -0.99, 1.0
    if npv(lo) * npv(hi) > 0:
        return np.nan
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if npv(lo) * npv(mid) > 0 else (lo, mid)
    return (1 + (lo + hi) / 2) ** 12 - 1


def max_drawdown(values) -> float:
    v = np.asarray(values, float)
    return float(np.min(v / np.maximum.accumulate(v) - 1))


# ---------- 用真實資料跑一個視窗 ----------
def window(monthly, start, n=N_MONTHS, buy="first", rate="savings"):
    idx = monthly.index.get_loc(start)
    w = monthly.iloc[idx: idx + n + 1]
    assert len(w) == n + 1, f"{start} 起資料不足 {n} 個月"
    prices = w[f"tr_{buy}"].to_numpy(copy=True)
    prices[-1] = w["tr_first"].iloc[-1]           # 一律在第 n 個月月初結算
    rates = w[f"rmonthly_{rate}"].to_numpy()[:n]
    return w, prices, rates


def daily_mdd(daily, w, prices, buy_dates, n=N_MONTHS, principal=PRINCIPAL):
    """以日資料計算各策略總資產（ETF + 現金）的最大回落"""
    paths = simulate(prices, w["rmonthly_savings"].to_numpy()[:n], n, principal)
    out = {}
    d = daily.set_index("date")["tr"]
    end = pd.Timestamp(w["first_date"].iloc[-1])
    for s, p in paths.items():
        # 每月月初的 ETF 持有單位與現金，於當月內固定（利息於月初入帳）
        units = np.zeros(n + 1)
        cash = np.zeros(n + 1)
        u = 0.0
        for t in range(n + 1):
            if t < n:
                u += {"LS": principal if t == 0 else 0,
                      "DCA": principal / n,
                      "E": dca_exposure(n) * principal if t == 0 else 0,
                      "BANK": 0}[s] / prices[t]
            units[t] = u
            cash[t] = p[t] - u * prices[t]
        seg = pd.Series(np.arange(n + 1), index=pd.to_datetime(buy_dates))
        k = seg.reindex(d.index, method="ffill").loc[buy_dates[0]:end].astype(int)
        val = units[k.values] * d.loc[k.index].values + cash[k.values]
        out[s] = max_drawdown(val)
    return out


def run_core(monthly, daily):
    rows, sens = [], []
    w, prices, rates = window(monthly, CORE_START)
    paths = simulate(prices, rates)
    final = {s: paths[s][-1] for s in STRATS}
    mdd_d = daily_mdd(daily, w, prices, list(w["first_date"]))
    infl = w["cpi"].iloc[-1] / w["cpi"].iloc[0]

    n = N_MONTHS
    for s in STRATS:
        v = paths[s]
        rows.append({
            "strategy": s,
            "final_value": v[-1],
            "multiple": v[-1] / PRINCIPAL,
            "real_final_value_2016TWD": v[-1] / infl,
            "cagr_total": (v[-1] / PRINCIPAL) ** (12 / n) - 1,
            "mdd_daily": mdd_d[s],
            "mdd_monthly": max_drawdown(v),
        })
    core = pd.DataFrame(rows).set_index("strategy")

    # ETF 部位的 IRR（只看投入 ETF 的錢，不含閒置現金）
    for s, flows in {"LS": np.r_[-PRINCIPAL, np.zeros(n - 1)],
                     "DCA": np.full(n, -PRINCIPAL / n),
                     "E": np.r_[-dca_exposure(n) * PRINCIPAL, np.zeros(n - 1)]}.items():
        units = np.sum(-flows / prices[:n])
        core.loc[s, "irr_etf_part"] = irr_monthly(np.r_[flows, units * prices[-1]])
    core.loc["BANK", "irr_etf_part"] = np.nan

    dec = pd.DataFrame([decompose(final)], index=[CORE_START])
    dec["exposure_w"] = dca_exposure(n)

    for buy in ["first", "mid"]:
        for rate in ["savings", "1y_float"]:
            _, p, r = window(monthly, CORE_START, buy=buy, rate=rate)
            f = {s: v[-1] for s, v in simulate(p, r).items()}
            sens.append({"buy_day": buy, "cash_rate": rate,
                         **{f"V_{s}": f[s] for s in STRATS}, **decompose(f)})

    path_df = pd.DataFrame(paths, index=w.index)
    return core, dec, pd.DataFrame(sens), path_df


def main():
    RES.mkdir(exist_ok=True)
    monthly = pd.read_csv(PROC / "monthly.csv", index_col="month")
    daily = pd.read_csv(PROC / "daily_tr.csv", parse_dates=["date"])
    core, dec, sens, paths = run_core(monthly, daily)

    core.to_csv(RES / "backtest_core.csv")
    dec.to_csv(RES / "decomposition_core.csv")
    sens.to_csv(RES / "sensitivity_core.csv", index=False)
    paths.to_csv(RES / "paths_core.csv")

    pd.set_option("display.float_format", lambda x: f"{x:,.4f}")
    print(f"=== 核心視窗 {CORE_START} 起 {N_MONTHS} 個月（活儲、月初扣款）===")
    print(core)
    print("\n=== 差距拆解（以總本金比例表示）===")
    print(dec)
    print("\n=== 敏感度 ===")
    print(sens[["buy_day", "cash_rate", "D", "D_exposure", "D_batch"]])


if __name__ == "__main__":
    main()
