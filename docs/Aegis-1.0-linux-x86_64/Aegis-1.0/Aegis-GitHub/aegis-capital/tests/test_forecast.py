"""Synthetic prices only. No network calls or provider credentials."""

import json

import exchange_calendars as xc
import numpy as np
import pandas as pd
import pytest

from aegis.daily import PriceError, csv_prices, fetch_daily, parse_daily
from aegis.forecast import forecast

CUTOFF = pd.Timestamp("2025-12-19 22:30Z")


def synthetic():
    sessions = xc.get_calendar("XNYS").sessions_window("2025-12-19", -100)
    return pd.Series(
        100 * np.exp(np.random.default_rng(32).normal(0, 0.01, 100).cumsum()),
        index=sessions,
    )


def test_walk_forward_dates_and_baseline():
    series = synthetic()
    result = forecast(series, CUTOFF)
    assert result["path"][-1]["date"] == "2025-12-29"  # Christmas holiday
    assert all(0 < x["lower"] < x["median"] < x["upper"] for x in result["path"])
    assert result["baselineMae"] == pytest.approx(
        np.abs(np.diff(series.values[69::5])).mean()
    )
    assert result["folds"][0]["actual"] == series.iloc[74]
    series.iloc[70:] += 1
    changed = forecast(series, CUTOFF)
    assert changed["folds"][0]["model"] == pytest.approx(result["folds"][0]["model"])


def test_reject_stale_and_bad_observations():
    series = synthetic()
    for bad in [
        series.iloc[1:],
        series[::-1],
        series.shift(),
        series * 0,
        pd.concat([series, series[-1:]]),
    ]:
        with pytest.raises(PriceError):
            forecast(bad, CUTOFF)
    with pytest.raises(PriceError, match="unfinished"):
        forecast(series, CUTOFF - pd.Timedelta(hours=1))
    with pytest.raises(PriceError, match="Stale"):
        forecast(series, CUTOFF + pd.Timedelta(days=3))
    series.iloc[-1] *= 2
    with pytest.raises(PriceError, match="corporate"):
        forecast(series, CUTOFF)
    series.index = series.index[:1].shift(-1).append(series.index[1:])
    with pytest.raises(PriceError, match="session"):
        forecast(series, CUTOFF)


def test_daily_provider():
    row = {
        "1. open": "10",
        "2. high": "12",
        "3. low": "9",
        "4. close": "11",
        "5. volume": "50",
    }
    data = {
        "Meta Data": {
            "2. Symbol": "IBM",
            "3. Last Refreshed": "2025-01-02",
            "5. Time Zone": "US/Eastern",
        },
        "Time Series (Daily)": {"2025-01-02": row},
    }
    assert parse_daily("IBM", json.dumps(data).encode()).tolist() == [11]
    with pytest.raises(PriceError, match="security"):
        parse_daily("AAPL", json.dumps(data).encode())
    row["2. high"] = "9"
    with pytest.raises(PriceError, match="OHLC"):
        parse_daily("IBM", json.dumps(data).encode())
    with pytest.raises(PriceError, match="Duplicate"):
        parse_daily("IBM", b'{"price":1,"price":2}')
    with pytest.raises(PriceError, match="quota"):
        parse_daily("IBM", b'{"Information":"sample quota response"}')


def test_provider_failure_does_not_include_key(monkeypatch):
    class Offline:
        def open(self, url, **kwargs):
            raise OSError(url)

    monkeypatch.setattr("aegis.daily.build_opener", lambda *args: Offline())
    # Exercise the simulated transport error as well as the separate denial test.
    monkeypatch.setattr("aegis.daily.require_network", lambda: None)
    with pytest.raises(PriceError) as error:
        fetch_daily("IBM", "dummy_token")
    assert "dummy_token" not in str(error.value)
    with pytest.raises(PriceError, match="Invalid ticker"):
        fetch_daily("MSFT", "demo")


def test_csv_contract():
    header = b"symbol,date,close,currency,basis\n"
    row = b"IBM,2025-12-01,10.45,USD,raw\n"
    assert csv_prices(header + row)["IBM"].iloc[0] == 10.45
    for bad in [
        row + row,
        row.replace(b"USD", b"EUR"),
        row.replace(b"raw", b"adjusted"),
    ]:
        with pytest.raises(PriceError):
            csv_prices(header + bad)


def test_return_models_and_cumulative_intervals():
    from aegis.forecast import _cumulative_interval

    # A +0.5 MA shock contributes 1.5 times to the two-day sum of returns.
    half = _cumulative_interval([1, 0.5, 0], 4)
    np.testing.assert_allclose(
        half, 1.95996398454 * 2 * np.sqrt([1, 3.25, 5.5]), rtol=1e-8
    )
    series = synthetic()
    run = forecast(series, CUTOFF)
    assert run["sma20"] == pytest.approx(series.iloc[-20:].mean())
    assert run["sma50"] == pytest.approx(series.iloc[-50:].mean())
    assert [trial["method"] for trial in run["trials"]] == [
        "ARIMA(1,1,0)",
        "AR(2)",
        "MA(1)",
    ]
    series.iloc[70:] += 1
    altered = forecast(series, CUTOFF)
    for test, other in zip(run["trials"], altered["trials"], strict=True):
        assert test["folds"][0]["model"] == pytest.approx(other["folds"][0]["model"])
        assert test["baselineMae"] == run["baselineMae"]
        assert len(test["path"]) == 5 and len(test["folds"]) == 6
        assert all(0 < x["lower"] < x["median"] < x["upper"] for x in test["path"])


def test_isolate_failed_model(monkeypatch):
    import aegis.forecast as module

    fit = module._fit

    def fail_one(prices, name):
        if name == "MA(1)":
            raise PriceError("Unstable")
        return fit(prices, name)

    monkeypatch.setattr(module, "_fit", fail_one)
    result = module.forecast(synthetic(), CUTOFF)
    assert result["failures"] == ["MA(1)"] and len(result["trials"]) == 2
