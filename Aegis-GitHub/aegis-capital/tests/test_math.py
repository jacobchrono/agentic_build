import pandas as pd
import pytest

from aegis.contracts import Settings
from aegis.finance import analyze, backtest_gate, dcf, paper, quarterize, risk
from aegis.providers import fixtures


def test_golden():
    assert quarterize([1, 3, 6, 10], "ocf") == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        quarterize([1, 3, 6, 10], "eps")
    assert dcf(10, 0, 0.1, 0, 20, 5, 5) == pytest.approx(17)
    with pytest.raises(ValueError):
        dcf(10, 0, 0.02, 0.02, 0, 0, 1)
    assert risk(pd.Series([10, 20, 15]), 2)["drawdown"] == -0.25


def test_limits():
    with pytest.raises(ValueError):
        paper(pd.Series([1] * 5), 20, 0.05)
    assert paper(pd.Series([1] * 20), 20, 0.05).sum() == pytest.approx(1)
    with pytest.raises(PermissionError):
        backtest_gate(False)


def test_ttm():
    ids, _, prices, facts, _ = fixtures().values()
    result = analyze(ids, prices, facts, Settings(cutoff=pd.Timestamp.now(tz="UTC")))
    assert result.iloc[0].revenue == 1198
    assert result.Institutional.between(0, 100).all()


def test_execution():
    from aegis.finance import simulate

    p = fixtures()["fact_price_daily"]
    signal = pd.Timestamp("2025-03-27T23:00Z")
    fills = simulate(p, signal)
    assert (fills.session > signal).all()
    assert fills.cash_used.sum() <= 100000
    assert fills.fees.sum() == pytest.approx(
        (fills.open * fills.quantity).sum() * 0.001
    )
    with pytest.raises(ValueError):
        simulate(p, p.available_at.max())
