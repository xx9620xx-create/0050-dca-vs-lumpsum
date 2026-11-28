"""用已知答案檢查 01_clean.py 的輸出。執行：先跑 src/01_clean.py，再跑 pytest -q"""
from pathlib import Path

import pandas as pd
import pytest

OUT = Path(__file__).resolve().parents[1] / "data" / "processed"


@pytest.fixture(scope="module")
def daily():
    return pd.read_csv(OUT / "daily_tr.csv", parse_dates=["date"]).set_index("date")


@pytest.fixture(scope="module")
def monthly():
    return pd.read_csv(OUT / "monthly.csv", index_col="month")


def test_split_no_fake_crash(daily):
    # 分割前最後交易日 188.65 → 調整後 47.1625；恢復買賣日收 47.57，差距應是正常日波動
    before = daily.loc[:"2025-06-17", "close_adj"].iloc[-1]
    after = daily.loc["2025-06-18", "close_adj"]
    assert before == pytest.approx(188.65 / 4)
    assert abs(after / before - 1) < 0.05


def test_ex_dividend_by_hand(daily):
    # 2017-02-08 除息 1.7，前一日收 73.3，當日收 71.75（皆為分割前，需 ÷4）
    tr = daily["tr"]
    prev = tr.loc[:"2017-02-07"].iloc[-1]
    expected = prev * (71.75 / 4 + 1.7 / 4) / (73.3 / 4)
    assert tr.loc["2017-02-08"] == pytest.approx(expected)


def test_tr_no_big_drop_on_ex_dates(daily):
    r = daily["tr"].pct_change()
    ex = daily.index[daily["div_adj"] > 0]
    assert (r.loc[ex] > -0.05).all()


def test_monthly_complete(monthly):
    months = pd.PeriodIndex(monthly.index, freq="M")
    full = pd.period_range("2003-06", "2026-10", freq="M")
    assert len(months) == 281 and months.equals(full)
    cols = ["close_first", "tr_first", "close_last", "tr_last",
            "rate_savings", "rate_1y_float", "cpi"]
    assert monthly[cols].notna().all().all()


def test_rate_units(monthly):
    # 年利率以 % 表示，月利率 = 年利率 / 100 / 12
    assert monthly["rate_savings"].between(0, 5).all()
    assert (monthly["rmonthly_savings"] - monthly["rate_savings"] / 1200).abs().max() < 1e-12
