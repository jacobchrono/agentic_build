"""Fixed-order research models with a common walk-forward scorecard."""

import warnings
from statistics import NormalDist

import exchange_calendars as xc
import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

from .daily import PriceError

HORIZON = 5
WINDOWS = 6
MODEL = "ARIMA(1,1,0)"
ORDERS = {MODEL: (1, 1, 0), "AR(2)": (2, 0, 0), "MA(1)": (0, 0, 1)}


def _cumulative_interval(impulse, variance):
    """Log-price uncertainty includes the covariance between future returns."""
    weights = np.cumsum(impulse)
    return NormalDist().inv_cdf(0.975) * np.sqrt(variance * np.cumsum(weights**2))


def _fit(prices, name):
    """Separate zero-drift log-level and stationary log-return specifications."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        levels = 100 * np.log(prices)
        sample = levels if name == MODEL else np.diff(levels)
        fit = ARIMA(sample, order=ORDERS[name], trend="n").fit()
        if not fit.mle_retvals["converged"]:
            raise PriceError("Fit did not converge")
        predicted = fit.get_forecast(HORIZON)
        if name == MODEL:
            log_path = np.column_stack(
                (predicted.predicted_mean, predicted.conf_int(alpha=0.05))
            )
        else:
            # AR/MA forecasts are returns. Accumulate to the same price target as ARIMA.
            center = levels[-1] + np.cumsum(predicted.predicted_mean)
            variance = fit.params[fit.param_names.index("sigma2")]
            half = _cumulative_interval(
                fit.impulse_responses(steps=HORIZON - 1), variance
            )
            log_path = np.column_stack((center, center - half, center + half))
        values = np.exp(log_path / 100)
        if (
            not np.isfinite(values).all()
            or np.any(values <= 0)
            or np.any(values[:, 2] <= values[:, 1])
        ):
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
    dates = market.sessions_window(latest, HORIZON + 1)[1:]
    trials = []
    failures = []
    for name in ORDERS:
        try:
            trials.append(_evaluate(name, history, prices, dates))
        except (np.linalg.LinAlgError, RuntimeWarning, FloatingPointError, ValueError):
            failures.append(name)
    if not trials:
        raise PriceError("No stable forecast fits")
    # Preserve primary-model fields for consumers. Never select on holdout errors.
    return {
        **trials[0],
        "trials": trials,
        "failures": failures,
        "last": float(prices[-1]),
        "asOf": str(latest.date()),
        "first": str(history.index[0].date()),
        "history": prices.tolist(),
        "sma20": float(prices[-20:].mean()),
        "sma50": float(prices[-50:].mean()),
    }


def _evaluate(name, history, prices, dates):
    folds = []
    for origin in range(len(prices) - HORIZON * WINDOWS, len(prices), HORIZON):
        point = _fit(prices[:origin], name)[-1, 0]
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
    path = _fit(prices, name)
    scores = pd.DataFrame(folds)
    return {
        "method": name,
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
