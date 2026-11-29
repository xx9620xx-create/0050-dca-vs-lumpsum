專題介紹:
 探討台灣元大50 ETF (0050)在過去十年間，採用單次投入與定期定額兩種投資的長期報酬表現。
執行步驟：
  1. 搜集近十年內0050歷史股價、除權息紀錄、市場利率及相關財經數據
  2. 利用python進行資料處理與回測程式碼
  3. 利用Ｒ語言統計分析與圖表
  4. 分析產出的圖表與結果
成員分工：
連振佑（Ａ）：Python 與資料處理
李宣黎(B)：R 與統計
張絜涵(c)：AI 紀錄、會議文件
 (網頁、簡報、影片三人合作)
資料來源：data/raw/README.md
環境：Windows／Mac、Python 3.15、R 4.6.2
安裝與執行順序：
 pip install -r requirements.txt
 python src/01_clean.py
 python src/02_backtest.py
 python src/03_rolling.py
 python src/04_figures.py
 python -m pytest -q
 R：開啟 .Rproj → renv::restore() → 依序 source("R/01_backtest_core.R") ～ 04_figures_R.R最小示例的預期輸出：D = −3.84、13 passed、勝率 2/160
大約執行時間：Python 約 10 秒，R 自助法約 10 秒
已知問題：Windows 智慧型應用程式控制、檔名不能有冒號
