"""
check_dividends.py — 除息資料完整性檢查（skill: dividend-check）

用法（在 repo 根目錄）：
  python skills/dividend-check/check_dividends.py --prices 價格檔1.csv [價格檔2.csv ...] \
         --dividends 除息檔.csv|.xlsx [...] [--split 2025-06-18]

原理：證交所的「漲跌」是以除權息參考價計算，所以「收盤價差 ≠ 漲跌」的交易日就是除息（或分割）日。
用價格資料推算出除息日，再和除息資料逐筆比對。
結束代碼：0 = 通過；1 = 發現問題（請人工檢查，不要繼續分析）
"""
import argparse
import sys

import pandas as pd


def load_prices(files):
    df = pd.concat([pd.read_csv(f, parse_dates=["日期"]) for f in files])
    df = df.sort_values("日期").drop_duplicates("日期").reset_index(drop=True)
    return df[["日期", "收盤價", "漲跌幅"]]


def load_dividends(files):
    rows = []
    for f in files:
        if f.endswith((".xlsx", ".xls")):
            d = pd.read_excel(f)
            d = d[pd.to_numeric(d["股利"], errors="coerce").notna()]
            rows.append(pd.DataFrame({"日期": pd.to_datetime(d["除息日"]), "股利": d["股利"].astype(float), "來源": f}))
        else:
            d = pd.read_csv(f, parse_dates=["日期"])
            d = d[d["權/息"] == "息"]
            rows.append(pd.DataFrame({"日期": d["日期"], "股利": d["權息值"].astype(float), "來源": f}))
    return pd.concat(rows).sort_values("日期").reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", nargs="+", required=True)
    ap.add_argument("--dividends", nargs="+", required=True)
    ap.add_argument("--split", nargs="*", default=[], help="已知的分割日，不算除息")
    a = ap.parse_args()

    px = load_prices(a.prices)
    dv = load_dividends(a.dividends)
    splits = set(pd.to_datetime(a.split))
    trading = set(px["日期"])

    gap = (px["收盤價"].diff().round(2) - px["漲跌幅"]).abs()
    implied = set(px.loc[gap > 0.011, "日期"]) - splits
    listed = set(dv["日期"])

    print(f"價格資料：{len(px)} 個交易日（{px['日期'].min().date()} ~ {px['日期'].max().date()}）")
    print(f"價格推算的除息日：{len(implied)} 個；除息資料：{len(listed)} 筆")

    problems = 0
    missing = sorted(implied - listed)
    if missing:
        problems += len(missing)
        print(f"\n❌ 缺漏：以下 {len(missing)} 天價格有除息跡象，但除息資料沒有：")
        for d in missing:
            print("   ", d.date())

    not_trading = sorted(d for d in listed - implied if d not in trading
                         and px["日期"].min() <= d <= px["日期"].max())
    if not_trading:
        problems += len(not_trading)
        print(f"\n❌ 日期錯誤：以下 {len(not_trading)} 筆除息日不是交易日：")
        for d in not_trading:
            print("   ", d.date(), d.strftime("(%A)"))

    no_sign = sorted(d for d in listed - implied if d in trading)
    if no_sign:
        problems += len(no_sign)
        print(f"\n❌ 對不上：以下 {len(no_sign)} 筆除息日當天，價格沒有除息跡象：")
        for d in no_sign:
            print("   ", d.date())

    # 合理性：加回股利後，除息日漲跌不應超過當時漲跌幅限制（2015-06-01 前 7%，之後 10%）
    close = px.set_index("日期")["收盤價"]
    for _, r in dv[dv["日期"].isin(implied)].iterrows():
        i = close.index.get_loc(r["日期"])
        ret = (close.iloc[i] + r["股利"]) / close.iloc[i - 1] - 1
        limit = 0.07 if r["日期"] < pd.Timestamp("2015-06-01") else 0.10
        if abs(ret) > limit + 1e-9:
            problems += 1
            print(f"\n❌ 股利可疑：{r['日期'].date()} 股利 {r['股利']}，加回後漲跌 {ret:.2%}，超過 {limit:.0%}")

    if problems:
        print(f"\n共 {problems} 個問題。請人工核對來源後再繼續，不要直接進行分析。")
        sys.exit(1)
    print(f"\n✅ 通過：{len(implied)} 個除息日全部對上，股利金額合理。")


if __name__ == "__main__":
    main()
