import pandas as pd
import pytest

from aegis.analytics import RULES, implied_growth_v1, measure, risk_v2
from aegis.finance import dcf, risk
from aegis.valuation import historical_beta, sensitivity


def test_metrics():
    values = {
        "currentAssets": 40,
        "currentDebt": 20,
        "cash": 5,
        "debt": 30,
        "assets": 100,
        "equity": 50,
        "ocf": 10,
        "profit": 8,
        "capex": 4,
        "fcf": 6,
    }
    assert [measure(values, r)["value"] for r in RULES.values()] == [
        20,
        0.25,
        0.3,
        0.6,
        2,
        0.5,
        0.4,
        -2,
        0.75,
    ]
    for a, b, op in RULES.values():
        assert measure({}, (a, b, op))["value"] is None
        for x in (float("nan"), True, float("inf")):
            assert measure({a: x, b: 1}, (a, b, op))["value"] is None
        if op == "/":
            assert measure({a: 1, b: 0}, (a, b, op))["value"] is None


def test_risk():
    days = pd.bdate_range("2025-01-06", periods=4)
    prices = pd.Series([100.0, 110.0, 88.0, 99.0], index=days)
    assert risk_v2(prices, days) == pytest.approx(
        {
            "momentum": -0.01,
            "drawdown": -0.2,
            "volatility": (252 * 0.03270833333333333) ** 0.5,
        }
    )
    prices.iloc[1] = float("nan")
    assert risk(prices, 1)["momentum"] == 0.125
    with pytest.raises(ValueError):
        risk_v2(prices, days)
    with pytest.raises(ValueError):
        risk_v2(prices.dropna(), days)
    assert historical_beta([100, 120, 96], [100, 110, 99]) == pytest.approx(2)
    with pytest.raises(ValueError):
        historical_beta([100, 120, 96], [100] * 3)


def test_gordon():
    # Level perpetuity EV 1000, equity 950, 10 million shares
    assert dcf(100, 0, 0.1, 0, 70, 20, 10) == pytest.approx(95)
    assert sensitivity([100] * 5, 0.1, 0, 50, 10) == pytest.approx(95)
    assert implied_growth_v1(95, 100, 0.1, 0, 70, 20, 10) == pytest.approx(0)
    assert dcf(100, 0, 0.11, 0, 70, 20, 10) < 95
    assert dcf(100, 0, 0.1, 0, 80, 20, 10) == pytest.approx(94)
    for price in (-1, 1e8, float("nan")):
        with pytest.raises(ValueError):
            implied_growth_v1(price, 100, 0.1, 0, 70, 20, 10)
    with pytest.raises(ValueError):
        implied_growth_v1(95, 100, 0.1, 0.1, 70, 20, 10)


def test_offline_pilot(capsys):
    import json
    from hashlib import sha256

    from aegis.data_cli import run
    from aegis.paths import SNAPSHOT

    if (
        sha256(SNAPSHOT.read_bytes()).hexdigest()
        != "eb8d85dd53f513633810d8fc2821778d813bd8164b71e34cfe1f70979a619689"
    ):
        pytest.skip("Requires December 13 vintage")
    run(["ratios", "--as-of", "2026-12-18T12:00:00Z", "--json"])
    data = json.loads(capsys.readouterr().out)
    for ticker, count in [("MSFT", 14), ("AAPL", 14), ("PFE", 12)]:
        t = data["companies"][ticker]["ttm"]
        assert sum(v is not None for v in t["ratios"].values()) == count
        assert len(t["additional"]) == 9
        assert (
            t["additional"]["working_capital_usd"]["value"]
            == t["usd"]["currentAssets"] - t["usd"]["currentDebt"]
        )
