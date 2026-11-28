"""
03_rolling.py — 歷史滾動 120 個月視窗（起點 2003-07 ~ 2016-10，共 160 個）
執行：python src/03_rolling.py（需先跑 01_clean.py）
輸出：results/rolling_120m.csv
"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# 載入 02_backtest.py（檔名開頭是數字，不能直接 import，所以用這個方法）
spec = importlib.util.spec_from_file_location("bt", ROOT / "src" / "02_backtest.py")
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def main():
    m = pd.read_csv(ROOT / "data" / "processed" / "monthly.csv", index_col="month")

    # ① 所有起點：從 "2003-07" 到 "2016-10"
    i1 = m.index.get_loc("2003-07")
    i2 = m.index.get_loc("2016-10")        # 找出 "2016-10" 在資料表的第幾列，和上一行找 "2003-07" 的寫法一樣。
    starts = list(m.index[i1 : i2 + 1])
    print("視窗數：", len(starts))       # 應該是 160

    rows = []
    for s in starts:
        # ② 取出這個起點的視窗，跑四種策略
        _, prices, rates = bt.window(m, s)

        paths = bt.simulate(prices, rates)
        final = {k: v[-1] for k, v in paths.items()}  # paths 裡每種策略都有 121 個月的資產路徑，v[-1] 取最後一個，也就是期末資產。結果會像 {"LS": 1.03億, "DCA": 5736萬, ...}。
        d = bt.decompose(final)
        rows.append({"start": s,
                     **{f"V_{k}": final[k] / bt.PRINCIPAL for k in bt.STRATS},
                     **d})

    res = pd.DataFrame(rows)
    res.to_csv(ROOT / "results" / "rolling_120m.csv", index=False)

    # ③ DCA 勝率
    wins = (res["D"] > 0).sum()       # res["D"] > 0 會得到 160 個 True／False，True 算 1、False 算 0，加起來就是 DCA 贏的次數。
    print(f"DCA 勝率：{wins}/{len(res)} = {wins / len(res):.4f}")
    print("D 中位數：", round(res["D"].median(), 4))
    print("D 分位數（5%、50%、95%）：", np.round(res["D"].quantile([0.05, 0.5, 0.95]).values, 4))
    print("分批淨效果為正的比例：", round((res["D_batch"] > 0).mean(), 4))


if __name__ == "__main__":
    main()