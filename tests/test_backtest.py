"""02_backtest.py 的已知答案測試。執行：pytest -q"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "02_backtest.py"
spec = importlib.util.spec_from_file_location("bt", SRC)
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def test_zero_return_zero_rate_all_equal_principal():
    paths = bt.simulate(np.ones(121), np.zeros(120))
    for s in bt.STRATS:
        assert paths[s][-1] == pytest.approx(bt.PRINCIPAL)


def test_exposure_is_50_4_percent():
    assert bt.dca_exposure(120) == pytest.approx(121 / 240)   # 0.5042


def test_hand_calculation_two_months():
    # 本金 200、2 期；價格 1 → 1.1 → 1.21；月利率 1%
    p = bt.simulate([1, 1.1, 1.21], [0.01, 0.01], n=2, principal=200)
    # DCA：t0 買 100 單位、現金 100；t1 現金 101、買 100/1.1 單位、剩 1；t2 現金 1.01
    assert p["DCA"][-1] == pytest.approx((100 + 100 / 1.1) * 1.21 + 1.01)
    assert p["LS"][-1] == pytest.approx(242)
    # E：w = (1/2 + 2/2)/2 = 0.75 → 150 單位、現金 50 → 50 × 1.01²
    assert p["E"][-1] == pytest.approx(150 * 1.21 + 50 * 1.01 ** 2)
    assert p["BANK"][-1] == pytest.approx(200 * 1.01 ** 2)


def test_rising_market_ls_beats_dca():
    prices = 1.01 ** np.arange(121)
    f = {s: v[-1] for s, v in bt.simulate(prices, np.zeros(120)).items()}
    assert f["LS"] > f["E"] > f["BANK"] and f["LS"] > f["DCA"]


def test_falling_market_dca_beats_ls():
    prices = 0.99 ** np.arange(121)
    f = {s: v[-1] for s, v in bt.simulate(prices, np.zeros(120)).items()}
    assert f["DCA"] > f["LS"]


def test_decomposition_identity():
    rng = np.random.default_rng(2026)
    prices = np.cumprod(np.r_[1, 1 + rng.normal(0.01, 0.05, 120)])
    f = {s: v[-1] for s, v in bt.simulate(prices, np.full(120, 0.001)).items()}
    d = bt.decompose(f)
    assert d["D"] == pytest.approx(d["D_exposure"] + d["D_batch"])


def test_irr_known_answer():
    # 期初 -100、12 個月後 +110 → 年化 10%
    assert bt.irr_monthly(np.r_[-100, np.zeros(11), 110]) == pytest.approx(0.10, abs=1e-8)


def test_core_ls_equals_total_return_ratio():
    m = pd.read_csv(Path(__file__).resolve().parents[1] / "data/processed/monthly.csv",
                    index_col="month")
    _, p, r = bt.window(m, "2016-10")
    ls = bt.simulate(p, r)["LS"][-1]
    assert ls / bt.PRINCIPAL == pytest.approx(m.loc["2026-10", "tr_first"] / m.loc["2016-10", "tr_first"])
