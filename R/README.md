# R 程式（B 負責）

在 RStudio 開啟 repo 根目錄為專案，依序 Source：

| 檔案 | 內容 | 輸出 |
|---|---|---|
| 00_functions.R | 共用函式：simulate、decompose、get_window、wilson、maxdd | — |
| 01_backtest_core.R | 驗算 + R 獨立重算核心視窗，並與 Python 比對 | results/backtest_core_R.csv |
| 02_rolling.R | 滾動 120 個月視窗（2003-07～2016-10，160 個） | results/rolling_120m_R.csv、rolling_summary_R.csv |
| 03_bootstrap.R | 區塊自助法（區塊 6/12/24 個月，各 10,000 次，種子 2026） | results/bootstrap_summary_R.csv |

只使用 base R，不需額外套件。
