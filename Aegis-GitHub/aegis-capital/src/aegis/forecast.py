"""ARIMA research experiment. No signal, recommendations or order interface."""

import warnings

import exchange_calendars as xc
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from .daily import PriceError

HORIZON = 5
WINDOWS = 6
MODEL = "Log ARIMA(1,1,0) · v1"


def _fit(prices):
    """Forecast log price with zero drift. Exponentiating returns conditional medians."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        fit = ARIMA(100 * np.log(prices), order=(1, 1, 0), trend="n").fit()
        if not fit.mle_retvals["converged"]:
            raise PriceError("ARIMA did not converge")
        prediction = fit.get_forecast(HORIZON)
        values = np.exp(
            np.column_stack(
                (prediction.predicted_mean, prediction.conf_int(alpha=0.05))
            )
            / 100
        )
        if not np.isfinite(values).all() or np.any(values <= 0):
            raise PriceError("Invalid forecast")
        return values


def forecast(closes: pd.Series, now: pd.Timestamp) -> dict:
    """Require a complete exchange-session window through the latest finalized close."""
    market = xc.get_calendar("XNYS")
    if (
        now.tzinfo is None
        or not isinstance(closes.index, pd.DatetimeIndex)
        or closes.index.tz is not None
        or not closes.index.is_unique
        or not closes.index.is_monotonic_increasing
        or len(closes) < 100
    ):
        raise PriceError("Need at least 100 distinct ordered daily closes")
    today = now.tz_convert("America/New_York").tz_localize(None).normalize()
    latest = market.date_to_session(today, direction="previous")
    if now < market.session_close(latest) + pd.Timedelta(hours=1):
        latest = market.previous_session(latest)
    if closes.index[-1] != latest:
        raise PriceError("Stale, future or unfinished session")
    # Fixed window matches compact API history. Do not impute missing sessions.
    history = closes.iloc[-100:]
    if not history.index.as_unit("ns").equals(
        market.sessions_window(latest, -100).as_unit("ns")
    ):
        raise PriceError("Missing or unexpected exchange session")
    prices = history.to_numpy(dtype=float)
    if not np.isfinite(prices).all() or min(prices) <= 0:
        raise PriceError("Invalid close")
    if np.any(np.abs(prices[1:] / prices[:-1] - 1) >= 0.35):
        raise PriceError("Large move requires corporate-action review")
    if np.ptp(prices[:70]) == 0:
        raise PriceError("Constant training sample")
    folds = []
    try:
        # The last training bar is origin-1. No evaluation observations enter that fit.
        for origin in range(len(prices) - HORIZON * WINDOWS, len(prices), HORIZON):
            point = _fit(prices[:origin])[-1, 0]
            terminal = origin + HORIZON - 1
            folds.append(
                {
                    "through": str(history.index[origin - 1].date()),
                    "target": str(history.index[terminal].date()),
                    "model": float(point),
                    "baseline": float(prices[origin - 1]),
                    "actual": float(prices[terminal]),
                }
            )
        path = _fit(prices)
    except (np.linalg.LinAlgError, RuntimeWarning, FloatingPointError, ValueError):
        raise PriceError("Unstable ARIMA fit") from None
    scores = pd.DataFrame(folds)
    dates = market.sessions_window(latest, HORIZON + 1)[1:]
    return {
        "method": MODEL,
        "last": float(prices[-1]),
        "asOf": str(latest.date()),
        "first": str(history.index[0].date()),
        "history": prices.tolist(),
        "path": [
            {
                "date": str(d.date()),
                "median": float(v[0]),
                "lower": float(v[1]),
                "upper": float(v[2]),
            }
            for d, v in zip(dates, path, strict=True)
        ],
        "folds": folds,
        "mae": float((scores.model - scores.actual).abs().mean()),
        "baselineMae": float((scores.baseline - scores.actual).abs().mean()),
    }
