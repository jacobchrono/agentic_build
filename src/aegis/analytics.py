"""Offline research extensions. No decision or execution hooks."""

import math
from datetime import UTC, datetime

import pandas as pd

from .finance import dcf, risk
from .performance import performance

# Numerator, denominator or subtrahend, operation
RULES = {
    "working_capital_usd": ("currentAssets", "currentDebt", "-"),
    "cash_ratio_x": ("cash", "currentDebt", "/"),
    "noncurrent_lt_debt_to_assets_x": ("debt", "assets", "/"),
    "noncurrent_lt_debt_to_equity_x": ("debt", "equity", "/"),
    "equity_multiplier_end_x": ("assets", "equity", "/"),
    "ocf_to_current_liabilities_end_x": ("ocf", "currentDebt", "/"),
    "capex_to_ocf_x": ("capex", "ocf", "/"),
    "profit_less_ocf_usd": ("profit", "ocf", "-"),
    "fcf_to_profit_x": ("fcf", "profit", "/"),
}


def measure(values, rule):
    a, b, op = rule
    inputs = {k: values.get(k) for k in (a, b)}
    result = {
        "inputs": inputs,
        "formula": f"{a} {op} {b}",
        "unit": "USD" if op == "-" else "x",
        "value": None,
    }
    if None in inputs.values():
        return result | {
            "status": "INSUFFICIENT DATA",
            "reason": "Missing " + ", ".join(k for k, v in inputs.items() if v is None),
        }
    if any(
        type(v) not in (float, int)
        or abs(v) > 1e308
        or not math.isfinite(v)
        or (v < 0 and k not in ("equity", "profit", "ocf", "fcf"))
        for k, v in inputs.items()
    ):
        return result | {
            "status": "INVALID INPUT",
            "reason": "Check magnitude, sign and numeric type",
        }
    if op == "/" and values[b] <= 0:
        return result | {"status": "NOT APPLICABLE", "reason": b + " must be positive"}
    value = values[a] - values[b] if op == "-" else values[a] / values[b]
    if not math.isfinite(value):
        return result | {"status": "MODEL FAILURE", "reason": "Overflow"}
    return result | {"status": "VALID", "value": value}


def ratios(report, symbol=None):
    packet = performance(report, symbol)
    packet.update(
        extension="ratios-1",
        calculated=datetime.now(UTC).isoformat(),
        validation="Research only. Review source mappings and period warnings.",
    )
    for company in packet["companies"].values():
        if company["withheld"]:
            continue
        for period in [*company["annual"], *company["quarterly"], company["ttm"]]:
            if not period["blocked"]:
                period["additional"] = {
                    k: measure(period["usd"], rule) for k, rule in RULES.items()
                }
    return packet


def risk_v2(adjusted, expected):
    """One complete, externally specified session window, including initial price."""
    if (
        not isinstance(expected, pd.DatetimeIndex)
        or len(expected) < 3
        or expected.hasnans
        or not expected.is_unique
        or not expected.is_monotonic_increasing
        or not isinstance(adjusted, pd.Series)
        or not adjusted.index.equals(expected)
        or adjusted.dtype.kind not in "iuf"
        or adjusted.isna().any()
        or not all(math.isfinite(x) and x > 0 for x in adjusted)
    ):
        raise ValueError("Require complete ordered positive adjusted prices")
    prices = adjusted.astype(float)
    result = {k: float(v) for k, v in risk(prices, len(expected) - 1).items()}
    result["volatility"] *= math.sqrt(252 / (len(expected) - 1))
    if not all(map(math.isfinite, result.values())):
        raise ValueError("Nonfinite risk")
    return result


def implied_growth_v1(price, fcff, wacc, terminal, debt, cash, shares):
    """Synthetic scenario or reviewed inputs only. USD millions, million shares."""
    if (
        any(
            type(x) not in (float, int) or abs(x) > 1e100 or not math.isfinite(x)
            for x in (price, fcff, wacc, terminal, debt, cash, shares)
        )
        or min(price, fcff, shares) <= 0
        or min(cash, debt) < 0
        or not -1 < terminal < wacc <= 1
        or wacc <= 0
    ):
        raise ValueError("Invalid reverse DCF inputs")

    def gap(g):
        delta = dcf(fcff, g, wacc, terminal, debt, cash, shares) - price
        if not math.isfinite(delta):
            raise ValueError("Nonfinite DCF")
        return delta

    lo, hi = -0.5, 1.0
    if not gap(lo) <= 0 <= gap(hi) or gap(lo) == gap(hi):
        raise ValueError("No identifiable growth in search range")
    for _ in range(64):
        mid = (lo + hi) / 2
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
    if abs(gap(mid)) > price * 1e-9:
        raise ValueError("Unstable solution")
    return mid
