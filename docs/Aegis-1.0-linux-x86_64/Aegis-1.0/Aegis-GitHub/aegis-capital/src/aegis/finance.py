"""USD millions except per-share amounts. Rates are fractions."""

import numpy as np
import pandas as pd


def quarterize(ytd: list[float], metric: str) -> list[float]:
    """One comparable fiscal year and vintage, additive flows only."""
    if (
        metric not in {"revenue", "profit", "ocf", "capex"}
        or len(ytd) != 4
        or not np.isfinite(ytd).all()
    ):
        raise ValueError("incompatible periods")
    return np.diff([0, *ytd]).tolist()


def perpetuity(fcff: float, wacc: float, growth: float) -> float:
    """Value at the end of the last explicit year, before discounting."""
    if wacc <= growth or wacc <= 0 or growth <= -1 or fcff <= 0:
        raise ValueError("invalid perpetuity")
    return fcff * (1 + growth) / (wacc - growth)


def dcf(
    fcff: float,
    growth: float,
    wacc: float,
    terminal: float,
    debt: float,
    cash: float,
    shares: float,
) -> float:
    """Five end-year FCFFs followed by Gordon perpetuity, then equity bridge."""
    if (
        shares <= 0
        or wacc <= terminal
        or wacc <= 0
        or min(terminal, growth) <= -1
        or fcff <= 0
    ):
        raise ValueError("invalid DCF")
    years = np.arange(1, 6)
    flows = fcff * (1 + growth) ** years
    pv = (flows / (1 + wacc) ** years).sum()
    residual = perpetuity(flows[-1], wacc, terminal) / (1 + wacc) ** 5
    return float((pv + residual + cash - debt) / shares)


def risk(adjusted: pd.Series, sessions: int) -> dict:
    """Adjusted closes include distributions. Never add cash dividends again."""
    returns = adjusted.pct_change(fill_method=None).dropna()
    if len(returns) < sessions:
        raise ValueError("short history")
    return {
        "momentum": adjusted.iloc[-1] / adjusted.iloc[-sessions - 1] - 1,
        "volatility": returns.std() * np.sqrt(sessions),
        "drawdown": (adjusted / adjusted.cummax() - 1).min(),
    }


def score(frame: pd.DataFrame, settings):
    factors = [
        "margin",
        "yield_fcf",
        "stability",
        "growth",
        "momentum",
        "bear_gap",
        "low_vol",
    ]
    if not np.isfinite(frame[factors]).all().all():
        raise ValueError("missing factor")
    ranks = frame[factors].rank(pct=True)
    for strategy, w in settings.weights.items():
        if min(w) < 0 or not np.isclose(sum(w), 1):
            raise ValueError("weights")
        frame[strategy] = 100 * (ranks @ np.array(w))
    return frame


def analyze(ids, prices, facts, settings) -> pd.DataFrame:
    rows = []
    for security, issuer, sector in ids.itertuples(index=False, name=None):
        history = facts[facts.issuer == issuer].tail(8)
        if (
            len(history) != 8
            or not history.period.dt.is_quarter_end.all()
            or not history.period.diff().dropna().dt.days.between(89, 92).all()
        ):
            raise ValueError("TTM gap")
        t = history.tail(4)
        latest = t.iloc[-1]
        prior = history.head(4).revenue.sum()
        sales = t.revenue.sum()
        if min(prior, sales, latest.assets, latest.shares) <= 0:
            raise ValueError("denominator")
        fcf = t.ocf.sum() - t.capex.sum()
        series = prices.loc[prices.security == security, "adjusted"]
        price = series.iloc[-1]
        values = {
            k: dcf(
                fcf,
                g,
                settings.wacc,
                settings.terminal,
                latest.debt,
                latest.cash,
                latest.shares,
            )
            for k, g in settings.scenarios.items()
        }
        stats = risk(series, settings.sessions)
        rows.append(
            dict(
                security=security,
                issuer=issuer,
                sector=sector,
                price=price,
                market_cap=price * latest.shares,
                revenue=sales,
                fcf=fcf,
                margin=t.profit.sum() / sales,
                growth=sales / prior - 1,
                yield_fcf=fcf / (price * latest.shares),
                stability=1 - latest.debt / latest.assets,
                **stats,
                **values,
                bear_gap=values["Bear"] / price - 1,
                low_vol=-stats["volatility"],
                stance="watch",
                evidence="E-" + security,
            )
        )
    return score(pd.DataFrame(rows), settings)


def paper(scores: pd.Series, minimum: int, cap: float) -> pd.Series:
    """Equal-weight screening baseline only. Mandate review is separate."""
    if scores.isna().any() or len(scores) < minimum or len(scores) * cap < 1:
        raise ValueError("infeasible")
    return pd.Series(1 / len(scores), index=scores.index)


def backtest_gate(historical: bool):
    if not historical:
        raise PermissionError("Historical membership unavailable")


def simulate(
    prices: pd.DataFrame,
    signal: pd.Timestamp,
    capital: float = 100000,
    fee_bps: float = 10,
) -> pd.DataFrame:
    """Isolated execution test. Equal weights, whole shares, fee-inclusive budget."""
    if capital <= 0 or fee_bps < 0:
        raise ValueError("invalid execution inputs")
    universe = prices.loc[prices.available_at <= signal, "security"].unique()
    eligible = prices[
        (prices.session > signal) & (prices.volume > 0) & prices.security.isin(universe)
    ]
    fills = eligible.sort_values("session").drop_duplicates("security").copy()
    if not len(universe) or len(fills) != len(universe):
        raise ValueError("missing next quote")
    fee = fee_bps / 10000
    fills["quantity"] = np.floor(
        capital / len(universe) / (fills.open * (1 + fee))
    ).astype(int)
    fills["fees"] = fills.quantity * fills.open * fee
    fills["cash_used"] = fills.quantity * fills.open + fills.fees
    if fills.cash_used.sum() > capital or (fills.quantity > fills.volume).any():
        raise ValueError("execution veto")
    return fills[["security", "session", "open", "quantity", "fees", "cash_used"]]
