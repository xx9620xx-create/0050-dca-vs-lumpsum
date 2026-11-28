"""
00_download_twse.py — 從證交所下載 0050 日成交資訊與除權息資料

在 repo 根目錄執行：
    python src/00_download_twse.py

會產生：
  data/raw/twse_stock_day/YYYYMM.json   每月一個，證交所回傳的原始內容（不修改）
  data/raw/twse_twt49u/YYYY.json        每年一個，除權除息計算結果表原始內容
  data/raw/0050_日成交_twse.csv          全部月份合併（欄位格式同 Mind 的檔案）
  data/raw/0050_除權息_twse.csv          0050 的除息紀錄
  data/raw/download_log.csv             每個檔案的下載時間、網址、SHA-256

特性：
  - 每次請求間隔 SLEEP 秒，避免對證交所造成負擔或被封鎖 IP
  - 已下載過的月份會跳過；中斷後重跑會接著下載
  - 只用 Python 標準函式庫，不需另外安裝套件
"""

import csv
import hashlib
import json
import re
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DAY_DIR = RAW / "twse_stock_day"
DIV_DIR = RAW / "twse_twt49u"

STOCK = "0050"
START = (2003, 6)          # 0050 上市月份
END = (2026, 10)           # 研究期間最後一個月
SLEEP = 4                  # 每次請求間隔秒數；被擋時調大
DAY_URL = ("https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY"
           "?date={y}{m:02d}01&stockNo={stock}&response=json")
DIV_URL = ("https://www.twse.com.tw/rwd/zh/exRight/TWT49U"
           "?startDate={y}0101&endDate={y}1231&response=json")
HEADERS = {"User-Agent": "Mozilla/5.0 (NCCU StatSoft course project; low-frequency)"}


# ---------- 下載 ----------
def fetch(url: str, dest: Path, log: list) -> dict:
    """下載一個網址存成原始 JSON；已存在就直接讀檔。失敗重試 3 次。"""
    if dest.exists():
        return json.loads(dest.read_text(encoding="utf-8"))
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
            data = json.loads(body.decode("utf-8"))
            dest.write_bytes(body)                      # 原樣保存
            log.append({"file": str(dest.relative_to(ROOT)), "url": url,
                        "downloaded_at": datetime.now().isoformat(timespec="seconds"),
                        "stat": data.get("stat", ""),
                        "sha256": hashlib.sha256(body).hexdigest()})
            time.sleep(SLEEP)
            return data
        except Exception as e:                          # 網路錯誤、被擋、回傳非 JSON
            wait = SLEEP * 5 * attempt
            print(f"  第 {attempt} 次失敗：{e}；{wait} 秒後重試")
            time.sleep(wait)
    raise SystemExit(f"下載失敗，請稍後重跑（已下載的不會重抓）：{url}")


def months(start, end):
    y, m = start
    while (y, m) <= end:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


# ---------- 解析 ----------
def roc_to_iso(s: str) -> str:
    """'115/10/01'、'94年05月19日' → '2026-10-01'、'2005-05-19'"""
    y, m, d = map(int, re.findall(r"\d+", s)[:3])
    return date(y + 1911, m, d).isoformat()


def num(s):
    s = str(s).replace(",", "").strip()
    if s in ("", "--", "---", "X0.00"):
        return ""
    v = re.findall(r"-?\d+(?:\.\d+)?", s)
    return v[-1] if v else ""


def change(s: str) -> str:
    """漲跌價差：'+0.85'、'-0.30'、'X0.00'（除權息日）、可能夾帶 HTML"""
    s = re.sub(r"<[^>]+>", "", str(s))
    v = re.findall(r"\d+(?:\.\d+)?", s)
    if not v:
        return "0"
    return ("-" if "-" in s else "") + v[-1]


def parse_day(data: dict) -> list:
    if data.get("stat") != "OK":
        return []
    f = data["fields"]
    i = {k: f.index(k) for k in f}
    rows = []
    for r in data["data"]:
        rows.append({
            "日期": roc_to_iso(r[i["日期"]]),
            "股票代碼": STOCK,
            "成交量": num(r[i["成交股數"]]),
            "成交金額": num(r[i["成交金額"]]),
            "開盤價": num(r[i["開盤價"]]),
            "最高價": num(r[i["最高價"]]),
            "最低價": num(r[i["最低價"]]),
            "收盤價": num(r[i["收盤價"]]),
            "漲跌幅": change(r[i["漲跌價差"]]),   # 欄名沿用 Mind 檔；內容是漲跌「價差」
            "交易筆數": num(r[i["成交筆數"]]),
        })
    return rows


def parse_div(data: dict) -> list:
    if data.get("stat") != "OK":
        return []
    f = data["fields"]
    def col(*names):               # 欄名在不同年份可能略有差異
        for n in names:
            if n in f:
                return f.index(n)
        raise KeyError(f"找不到欄位 {names}；實際欄位：{f}")
    c = {"date": col("資料日期"), "code": col("股票代號"),
         "pre": col("除權息前收盤價"), "ref": col("除權息參考價"),
         "val": col("權值+息值", "權值+ 息值"), "type": col("權/息"),
         "up": col("漲停價格"), "dn": col("跌停價格"),
         "open": col("開盤競價基準"), "ref2": col("減除股利參考價")}
    rows = []
    for r in data["data"]:
        if str(r[c["code"]]).strip() != STOCK:
            continue
        rows.append({
            "日期": roc_to_iso(r[c["date"]]), "股票代碼": STOCK,
            "除權息前收盤價": num(r[c["pre"]]), "除權息後收盤價": num(r[c["ref"]]),
            "權息值": num(r[c["val"]]), "權/息": str(r[c["type"]]).strip(),
            "漲停價格": num(r[c["up"]]), "跌停價格": num(r[c["dn"]]),
            "開盤價": num(r[c["open"]]), "減除股利參考價": num(r[c["ref2"]]),
        })
    return rows


def write_csv(path: Path, rows: list):
    with path.open("w", newline="", encoding="utf-8-sig") as fh:   # utf-8-sig：Excel 開啟不亂碼
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    DAY_DIR.mkdir(parents=True, exist_ok=True)
    DIV_DIR.mkdir(parents=True, exist_ok=True)
    log = []

    ms = list(months(START, END))
    day_rows = []
    for k, (y, m) in enumerate(ms, 1):
        print(f"[日成交 {k}/{len(ms)}] {y}-{m:02d}")
        data = fetch(DAY_URL.format(y=y, m=m, stock=STOCK), DAY_DIR / f"{y}{m:02d}.json", log)
        rows = parse_day(data)
        if not rows:
            print(f"  ⚠ {y}-{m:02d} 沒有資料：{data.get('stat')}")
        day_rows += rows

    div_rows = []
    for y in range(START[0], END[0] + 1):
        print(f"[除權息] {y}")
        div_rows += parse_div(fetch(DIV_URL.format(y=y), DIV_DIR / f"{y}.json", log))

    day_rows.sort(key=lambda r: r["日期"])
    div_rows.sort(key=lambda r: r["日期"])
    write_csv(RAW / "0050_日成交_twse.csv", day_rows)
    write_csv(RAW / "0050_除權息_twse.csv", div_rows)

    if log:   # 追加下載紀錄
        lp = RAW / "download_log.csv"
        new = not lp.exists()
        with lp.open("a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=list(log[0]))
            if new:
                w.writeheader()
            w.writerows(log)

    dates = [r["日期"] for r in day_rows]
    print(f"\n完成：日成交 {len(day_rows)} 列（{dates[0]} ~ {dates[-1]}），"
          f"重複日期 {len(dates) - len(set(dates))}；除息 {len(div_rows)} 筆")


if __name__ == "__main__":
    main()
