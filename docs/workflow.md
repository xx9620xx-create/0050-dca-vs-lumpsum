# AI 協作流程（AI workflow）

圖例：🧑 = 人工決策點　🤖 = AI 產出　📄 = 證據檔案

```mermaid
flowchart TD
    D["① Define 定義<br/>🧑 組員決定：研究問題、期間 2016/10–2026/10<br/>🧑 現金用活儲、補 2003–2016 資料<br/>📄 docs/spec_backtest.md、會議紀錄"]
    P["② Plan 規劃<br/>🤖 AI 拆解任務：清理 → 回測 → 滾動 → 自助法<br/>🧑 組員分工：A Python／B R／C 文件<br/>📄 AI 紀錄 AI-07"]
    R["③ Review 審查<br/>🧑 檢查 AI 方案：選 A 補資料（不選只用多頭期間）<br/>🧑 決定直接更正玩股網日期錯誤<br/>📄 AI 紀錄 AI-02、AI-04"]
    C["④ Code 實作<br/>🤖 AI 產生 01_clean.py、02_backtest.py、R 程式<br/>🧑 A 填寫 03_rolling.py；B 修改圖 5 標籤<br/>📄 src/、R/、GitHub commits"]
    T["⑤ Test 測試<br/>🧑 已知答案測試：13 項 pytest<br/>🧑 R 與 Python 獨立計算，結果一致（2/160）<br/>📄 tests/、results/log_01_R.txt"]
    F["⑥ Reflect 修正<br/>發現錯誤：缺 12 筆除息、玩股網日期誤植、<br/>2008 銀行改組、AI 指錯面板位置<br/>🧑 判斷原因並修正後重測<br/>📄 除錯紀錄 B-01～B-12"]

    D --> P --> R --> C --> T
    T -- "測試失敗" --> F
    F -- "修正後重跑" --> C
    T -- "通過" --> OK["✅ 結果寫入報告"]
```
