"""Point-in-time USD company valuation. No inference, network or trade actions."""

import math
import re
from datetime import datetime
from statistics import median
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import AwareDatetime, Field, model_validator

from .company import trailing
from .contracts import Strict
from .finance import perpetuity
from .ops.store import digest
from .providers import check_prices


class Scenario(Strict):
    growth: float = Field(gt=-1, le=1)
    margin: float = Field(gt=0, le=1)
    reinvestment: float = Field(ge=0, lt=1)
    terminal_growth: float = Field(gt=-1, lt=1)
    exit_ebit: float = Field(gt=0)


class Peer(Strict):
    symbol: str = Field(min_length=1)
    sector: str
    available_at: AwareDatetime
    evidence: str = Field(min_length=1)
    enterprise_value: float
    ttm_ebit: float


class Inputs(Strict):
    """One dated operator assumption set. All dollar amounts are absolute USD."""

    symbol: str
    cutoff: AwareDatetime
    evidence: str = Field(min_length=1)
    benchmark: str | None = None
    sessions: int = Field(default=252, ge=20, le=1260)
    tax: float | None = Field(default=None, ge=0, lt=1)
    risk_free: float | None = Field(default=None, ge=-0.1, lt=1)
    equity_premium: float | None = Field(default=None, ge=0, lt=1)
    credit_spread: float | None = Field(default=None, ge=0, lt=1)
    borrowing_yield: float | None = Field(default=None, ge=0, lt=1)
    coupon: float | None = Field(default=None, ge=0, lt=1)
    opening_book_debt: float | None = Field(default=None, ge=0)
    book_debt: float | None = Field(default=None, ge=0)
    market_debt: float | None = Field(default=None, ge=0)
    preferred: float | None = Field(default=None, ge=0)
    preferred_cost: float | None = Field(default=None, ge=0, lt=1)
    minority: float | None = Field(default=None, ge=0)
    other_assets: float | None = Field(default=None, ge=0)
    diluted_shares: float | None = Field(default=None, gt=0)
    years: int = Field(default=5, ge=1, le=15)
    scenarios: dict[Literal["bear", "base", "bull"], Scenario] = Field(
        default_factory=dict
    )
    peers: list[Peer] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_set(self):
        if self.scenarios and set(self.scenarios) != {"bear", "base", "bull"}:
            raise ValueError("Supply all three scenarios")
        if self.credit_spread is not None and self.borrowing_yield is not None:
            raise ValueError("Choose one marginal debt input")
        if self.benchmark is not None and (
            not self.benchmark.strip() or self.benchmark.upper() == self.symbol.upper()
        ):
            raise ValueError("Self benchmark")
        if len(
            {self.symbol.upper(), *(p.symbol.upper() for p in self.peers)}
        ) != 1 + len(self.peers):
            raise ValueError("Duplicate or self peer")
        return self


def restriction(p):
    """Conservative applicability screen. Never promote unreviewed private coverage."""
    if p.get("experimental"):
        return "Private issuer awaiting mapping review"
    sic = str(p.get("sic", ""))
    if (
        p["symbol"] == "JPM"
        or sic.startswith(("6", "49"))
        or re.search(
            r"bank|financ|insurance|insurer|\breit\b|real estate|brokerage|utilit",
            p["sector"] + " " + str(p.get("industry", "")),
            re.IGNORECASE,
        )
    ):
        return "Financial, real estate or regulated issuer requires a sector-specific model"
    return None


def statements(p):
    """Use Aegis' two fiscal windows. Never sum balance sheets or per-share data."""
    rows = p["quarters"][-8:]
    t = trailing(rows)
    if not t or t != p["ttm"] or len({r["id"] for r in rows}) != 8:
        raise ValueError("Missing or unreconciled trailing window")
    for q in rows:
        if q.get("capex", 0) < 0 or ("fcf" in q and q["fcf"] != q["ocf"] - q["capex"]):
            raise ValueError("Cash flow reconciliation failed")
        if q.get("accepted") and datetime.fromisoformat(
            q["accepted"]
        ) > datetime.fromisoformat(p["as_of"]):
            raise ValueError("Filing unavailable at snapshot")
    totals = {
        k: sum(r[k] for r in rows[-4:])
        if all(r.get(k) is not None for r in rows[-4:])
        else None
        for k in (
            "sales",
            "gross",
            "op",
            "profit",
            "ocf",
            "capex",
            "dividends",
            "buybacks",
        )
    }
    for key in ("sales", "profit", "ocf"):
        if key not in t:
            totals[key] = None
        elif totals[key] != t[key]:
            raise ValueError("Trailing reconciliation failed")
    return totals


class Ledger:
    """Each result carries its own contract and points to the immutable input bundle."""

    def __init__(self, p, cfg):
        self.cfg = cfg
        self.rows = {}
        self.source = {
            "packet": digest(p),
            "inputs": digest(cfg.model_dump(mode="json")),
        }
        self.block = restriction(p)

    def add(
        self,
        key,
        formula,
        inputs,
        units,
        compute,
        *,
        assume="As supplied",
        limit="Historical inputs may change",
        block=None,
    ):
        missing = [name for name, v in inputs.items() if v is None]
        value = None
        if not missing and not block:
            try:
                value = compute(**inputs)
                if isinstance(value, (float, int)) and not math.isfinite(value):
                    raise ValueError("Non-finite result")
            except (ZeroDivisionError, OverflowError, ValueError) as exc:
                value = None
                block = str(exc) or type(exc).__name__
        self.rows[key] = {
            "formula": formula,
            "inputs": inputs,
            "units": units,
            "value": value,
            "evidence": dict(self.source),
            "calculated_at": self.cfg.cutoff.isoformat(),
            "assumptions": assume,
            "missing": missing,
            "limitations": limit,
            "withheld": block,
        }
        return value

    def ratio(self, key, numerator, denominator, *, unit="x", block=None):
        a, x = numerator
        b, y = denominator
        return self.add(
            key,
            f"{a} / {b}",
            {a: x, b: y},
            unit,
            lambda **v: v[a] / v[b],
            block=block
            or (
                "Nonpositive or immaterial denominator"
                if y is not None and y <= 1e-8
                else None
            ),
            limit="Point-in-time numerator and trailing flows where indicated",
        )


def core(book, p):
    cfg = book.cfg
    q = p["quarters"]
    t = statements(p)
    for k, v in t.items():
        fields = {r["end"]: r.get(k) for r in q[-4:]}
        book.add(
            "ttm_" + k,
            "sum of four discrete quarters",
            fields,
            "USD",
            lambda **periods: sum(periods.values()),
            block="Incomparable flow" if v is None else None,
            limit="No annualized partial periods",
        )
    prior = sum(r["sales"] for r in q[-8:-4]) if "salesGrowth" in p["ttm"] else None
    book.add(
        "ttm_growth",
        "TTM sales / prior TTM sales - 1",
        {"current": t["sales"], "prior": prior},
        "fraction",
        lambda current, prior: current / prior - 1,
    )
    for old, new in zip(q[-8:-4], q[-4:], strict=True):
        book.add(
            "sales_growth_" + new["end"],
            "quarter sales / year-ago quarter sales - 1",
            {"current": new["sales"], "prior": old["sales"]},
            "fraction",
            lambda current, prior: current / prior - 1,
            block="Fiscal break or amendment"
            if any(x.get("breaks") or x.get("amended") for x in (old, new))
            else None,
        )
    book.ratio(
        "operating_margin",
        ("ttm_op", t["op"]),
        ("ttm_sales", t["sales"]),
        unit="fraction",
    )
    t["fcf"] = book.add(
        "ttm_fcf",
        "operating cash flow - capital expenditure",
        {"ocf": t["ocf"], "capex": t["capex"]},
        "USD",
        lambda ocf, capex: ocf - capex,
        block=book.block,
        limit="Reported cash measure, unsuitable for discounting at WACC",
    )
    latest = q[-1]
    for field in (
        "cash",
        "assets",
        "liabilities",
        "equity",
        "currentAssets",
        "currentDebt",
        "debt",
    ):
        label = {
            "currentDebt": "current_liabilities",
            "debt": "noncurrent_long_term_debt",
        }.get(field, field)
        book.add(
            "balance_" + label,
            "latest reported balance",
            {"balance": latest.get(field)},
            "USD",
            lambda balance: balance,
            assume="Quarter-end stock",
            limit="No summation across quarters",
        )
    book.ratio(
        "current_ratio",
        ("current_assets", latest.get("currentAssets")),
        ("current_liabilities", latest.get("currentDebt")),
        block=book.block,
    )
    book.ratio(
        "debt_to_equity",
        ("book_debt", cfg.book_debt),
        ("book_equity", latest.get("equity")),
        block=book.block,
    )
    book.ratio(
        "debt_to_assets",
        ("book_debt", cfg.book_debt),
        ("total_assets", latest.get("assets")),
        block=book.block,
    )
    capital = []
    for name, row, debt in (
        ("opening", q[-5], cfg.opening_book_debt),
        ("closing", latest, cfg.book_debt),
    ):
        capital.append(
            book.add(
                name + "_capital",
                "book equity + interest-bearing debt - cash",
                {
                    "equity": row.get("totalEquity", row.get("equity")),
                    "debt": debt,
                    "cash": row.get("cash"),
                },
                "USD",
                lambda equity, debt, cash: equity + debt - cash,
                block=book.block,
                assume="All reported cash excluded from operating capital",
            )
        )
    avg = book.add(
        "average_capital",
        "(opening + closing) / 2",
        {"opening": capital[0], "closing": capital[1]},
        "USD",
        lambda opening, closing: (opening + closing) / 2,
        block=book.block,
    )
    nopat = book.add(
        "nopat",
        "TTM operating income * (1 - tax)",
        {"ebit": t["op"], "tax": cfg.tax},
        "USD",
        lambda ebit, tax: ebit * (1 - tax),
        block=book.block,
        assume="Normalized operating tax rate",
    )
    book.ratio(
        "roic",
        ("nopat", nopat),
        ("average_capital", avg),
        unit="fraction",
        block=book.block,
    )
    return t


def market_window(frame, cfg):
    """Use the last then-available version per issuer/session before aligning returns."""
    check_prices(frame)
    if (
        "basis" not in frame
        or frame["basis"].isna().any()
        or not frame["basis"].eq("total_return").all()
    ):
        raise ValueError("Total-return adjusted histories and raw closes required")
    if (frame.available_at < frame.session).any():
        raise ValueError("Invalid market timestamps")
    cutoff = pd.Timestamp(cfg.cutoff)
    import exchange_calendars as xc

    from .finnhub import finalized

    cal = xc.get_calendar("XNYS")
    end = finalized(cal, cutoff)
    sessions = cal.sessions_window(end, -(cfg.sessions + 1)).tz_localize("UTC")
    known = frame[
        (frame.available_at <= cutoff) & (frame.session <= sessions[-1])
    ].sort_values("available_at")
    # Ignore unrelated securities and dates outside either experiment.
    first = cal.sessions_window(end, -max(100, cfg.sessions + 1))[0].tz_localize("UTC")
    known = known[
        known.security.isin([cfg.symbol, cfg.benchmark]) & (known.session >= first)
    ]
    closing = (
        known.session.dt.tz_convert("UTC")
        .dt.tz_localize(None)
        .map(cal.schedule["close"])
    )
    if closing.isna().any() or (known.available_at < closing).any():
        raise ValueError("Invalid session or pre-close observation")
    # Freeze each raw close at its own UTC day-end for the walk-forward experiment.
    # Later corrections can inform today's valuation but must not enter an older fit.
    observed = known[
        (known.security == cfg.symbol)
        & (known.available_at < known.session + pd.Timedelta(days=1))
    ]
    raw = (
        observed.drop_duplicates("session", keep="last")
        .set_index("session")
        .close.sort_index()
    )
    known = known.drop_duplicates(["session", "security"], keep="last")
    close = known[known.security == cfg.symbol].set_index("session").close.sort_index()
    adjusted = known.pivot(index="session", columns="security", values="adjusted")
    panel = adjusted.reindex(index=sessions, columns=[cfg.symbol, cfg.benchmark])
    return close, panel, raw


def historical_beta(asset, benchmark):
    a, b = (np.diff(x) / np.asarray(x[:-1]) for x in (asset, benchmark))
    if np.var(b) < 1e-14:
        raise ValueError("Benchmark variance too small")
    return float(np.cov(a, b, ddof=1)[0, 1] / np.var(b, ddof=1))


def capital_cost(book, p, equity, beta):
    cfg = book.cfg
    treasury = (
        p["ten_year"]
        if (cfg.cutoff.date() - datetime.fromisoformat(p["yield_date"]).date()).days
        in range(8)
        else None
    )
    rf = book.add(
        "risk_free",
        "configured fraction"
        if cfg.risk_free is not None
        else "Treasury ten-year percent / 100",
        {"rate": cfg.risk_free if cfg.risk_free is not None else treasury},
        "annual fraction",
        lambda rate: rate if cfg.risk_free is not None else rate / 100,
        limit="Nominal USD. Snapshot yield expires after seven days",
    )
    ke = book.add(
        "cost_equity",
        "risk_free + beta * equity_premium",
        {"risk_free": rf, "beta": beta, "equity_premium": cfg.equity_premium},
        "annual fraction",
        lambda risk_free, beta, equity_premium: risk_free + beta * equity_premium,
        assume="Single-factor CAPM, annual expected premium",
        limit="Historical beta may be unstable",
    )
    direct = cfg.borrowing_yield is not None
    kd = book.add(
        "cost_debt",
        "marginal borrowing yield" if direct else "risk_free + current credit spread",
        {"yield_now": cfg.borrowing_yield}
        if direct
        else {"risk_free": rf, "spread": cfg.credit_spread},
        "annual fraction",
        lambda **x: sum(x.values()),
        assume="Current pretax marginal funding cost",
        limit="A historical bond coupon is never used as a current borrowing cost",
    )
    weights = {
        "E": equity,
        "D": cfg.market_debt,
        "P": cfg.preferred,
        "ke": ke,
        "kd": 0 if cfg.market_debt == 0 else kd,
        "tax": cfg.tax,
        "kp": 0 if cfg.preferred == 0 else cfg.preferred_cost,
    }
    return book.add(
        "wacc",
        "(E*ke + D*kd*(1-tax) + P*kp) / (E+D+P)",
        weights,
        "annual fraction",
        lambda E, D, P, ke, kd, tax, kp: (
            (E * ke + D * kd * (1 - tax) + P * kp) / (E + D + P)
        ),
        assume="Market weights and currently usable interest tax shield",
        block=book.block,
        limit="One capital structure and marginal tax rate across forecast years",
    )


def multiples(book, p, t, price):
    cfg = book.cfg
    latest = p["quarters"][-1]
    shares = p.get("shares") or {}
    stale = (
        shares
        and not 0
        <= (cfg.cutoff.date() - datetime.fromisoformat(shares["date"]).date()).days
        <= 135
    )
    equity = book.add(
        "market_cap",
        "raw close * cover shares",
        {"close": price, "shares": shares.get("value")},
        "USD",
        lambda close, shares: close * shares,
        assume="One listed class represents common equity",
        limit="Cover shares can differ from current and diluted counts",
        block="Stale or future share count" if stale else None,
    )
    bridge = book.add(
        "net_claims",
        "debt + preferred + minority - cash - other assets",
        {
            "debt": cfg.market_debt,
            "preferred": cfg.preferred,
            "minority": cfg.minority,
            "cash": latest.get("cash"),
            "other_assets": cfg.other_assets,
        },
        "USD",
        lambda debt, preferred, minority, cash, other_assets: (
            debt + preferred + minority - cash - other_assets
        ),
        assume="All cash is surplus. Other assets exclude cash",
        block=book.block,
        limit="Provide current claim values, including explicit zeros",
    )
    ev = book.add(
        "enterprise_value",
        "market_cap + net_claims",
        {"market_cap": equity, "net_claims": bridge},
        "USD",
        lambda market_cap, net_claims: market_cap + net_claims,
        block=book.block,
    )
    for name, numer, den in (
        ("ev_sales", ("ev", ev), ("ttm_sales", t["sales"])),
        ("ev_ebit", ("ev", ev), ("ttm_op", t["op"])),
        ("pe", ("equity", equity), ("ttm_profit", t["profit"])),
        ("price_fcf", ("equity", equity), ("ttm_fcf", t["fcf"])),
    ):
        book.ratio(name, numer, den, block=book.block)
    values = []
    for peer in cfg.peers:
        reason = None
        if (
            peer.sector != p["sector"]
            or not 0 <= (cfg.cutoff - peer.available_at).total_seconds() <= 7 * 86400
            or peer.enterprise_value <= 0
        ):
            reason = "Sector, date or EV outside comparable set"
        multiple = book.ratio(
            "peer." + peer.symbol,
            ("ev", peer.enterprise_value),
            ("ttm_ebit", peer.ttm_ebit),
            block=book.block or reason,
        )
        if multiple is not None:
            values.append(multiple)
    mid = book.add(
        "peer_median",
        "median of eligible trailing EV/EBIT",
        {"multiples": values or None},
        "x",
        lambda multiples: median(multiples),
        block=book.block,
        limit="Operator-selected sector peers, no growth adjustment",
    )
    book.add(
        "peer_implied_ev",
        "median EV/EBIT * TTM operating income",
        {"multiple": mid, "ebit": t["op"]},
        "USD",
        lambda multiple, ebit: multiple * ebit,
        block=book.block
        or ("Nonpositive EBIT" if t["op"] is not None and t["op"] <= 0 else None),
    )
    return equity, bridge


def discounted(book, sales, wacc, bridge):
    cfg = book.cfg
    for name, case in cfg.scenarios.items():
        prefix = "dcf." + name + "."
        limit = "Constant drivers, annual end-of-year flows, no midyear adjustment"

        def add(
            key, formula, inputs, units, compute, block=None, prefix=prefix, limit=limit
        ):
            return book.add(
                prefix + key,
                formula,
                inputs,
                units,
                compute,
                block=book.block or block,
                assume="Operator scenario, constant capital structure",
                limit=limit,
            )

        revenue = sales
        pv = []
        invalid = (
            "Nonpositive discount rate" if wacc is not None and wacc <= 0 else None
        )
        for year in range(1, cfg.years + 1):
            y = f"year_{year}."
            revenue = add(
                y + "sales",
                "previous sales * (1 + growth)",
                {"previous": revenue, "growth": case.growth},
                "USD",
                lambda previous, growth: previous * (1 + growth),
            )
            ebit = add(
                y + "ebit",
                "sales * operating margin",
                {"sales": revenue, "margin": case.margin},
                "USD",
                lambda sales, margin: sales * margin,
            )
            nopat = add(
                y + "nopat",
                "EBIT * (1 - tax)",
                {"ebit": ebit, "tax": cfg.tax},
                "USD",
                lambda ebit, tax: ebit * (1 - tax),
            )
            reinvest = add(
                y + "reinvestment",
                "NOPAT * net reinvestment rate",
                {"nopat": nopat, "rate": case.reinvestment},
                "USD",
                lambda nopat, rate: nopat * rate,
            )
            flow = add(
                y + "fcff",
                "NOPAT - net reinvestment",
                {"nopat": nopat, "reinvestment": reinvest},
                "USD",
                lambda nopat, reinvestment: nopat - reinvestment,
            )
            factor = add(
                y + "discount_factor",
                "(1 + WACC)^(-year)",
                {"rate": wacc, "year": year},
                "x",
                lambda rate, year: (1 + rate) ** (-year),
                invalid,
            )
            pv.append(
                add(
                    y + "pv",
                    "FCFF * discount factor",
                    {"fcff": flow, "factor": factor},
                    "USD",
                    lambda fcff, factor: fcff * factor,
                    invalid,
                )
            )
        explicit = add(
            "pv_flows",
            "sum of discounted FCFF",
            {"flows": pv if None not in pv else None},
            "USD",
            lambda flows: sum(flows),
            invalid,
        )
        for method in ("growth", "exit"):
            if method == "growth":
                bad = (
                    "WACC must exceed growth"
                    if wacc is not None and wacc - case.terminal_growth <= 1e-8
                    else invalid
                )
                tv = add(
                    "growth.terminal",
                    "last FCFF * (1 + g) / (WACC - g)",
                    {"fcff": flow, "wacc": wacc, "growth": case.terminal_growth},
                    "USD",
                    perpetuity,
                    bad,
                )
            else:
                tv = add(
                    "exit.terminal",
                    "final EBIT * exit EV/EBIT",
                    {"ebit": ebit, "multiple": case.exit_ebit},
                    "USD",
                    lambda ebit, multiple: ebit * multiple,
                )
            terminal = add(
                method + ".pv_terminal",
                "terminal value * final discount factor",
                {"tv": tv, "factor": factor},
                "USD",
                lambda tv, factor: tv * factor,
            )
            enterprise = add(
                method + ".ev",
                "PV of explicit cash flows + PV of terminal value",
                {"explicit": explicit, "terminal": terminal},
                "USD",
                lambda explicit, terminal: explicit + terminal,
            )
            add(
                method + ".terminal_share",
                "PV terminal / enterprise value",
                {"terminal": terminal, "ev": enterprise},
                "fraction",
                lambda terminal, ev: terminal / ev,
            )
            equity = add(
                method + ".equity",
                "enterprise value - net claims",
                {"ev": enterprise, "net_claims": bridge},
                "USD",
                lambda ev, net_claims: ev - net_claims,
            )
            add(
                method + ".per_share",
                "common equity / diluted shares",
                {"equity": equity, "shares": cfg.diluted_shares},
                "USD/share",
                lambda equity, shares: equity / shares,
                "Nonpositive residual equity"
                if equity is not None and equity <= 0
                else None,
            )
        if name == "base":
            for dr in (-0.01, 0, 0.01):
                for dg in (-0.005, 0, 0.005):
                    rate = wacc + dr if wacc is not None else None
                    g = case.terminal_growth + dg
                    bad = rate is not None and (
                        rate <= 0 or rate - g <= 1e-8 or g <= -1
                    )
                    add(
                        f"sensitivity.{round(dr * 10000)}bp.{round(dg * 10000)}bp",
                        "(sum(FCFF_t / (1+r)^t) + terminal FCFF * (1+g) / (r-g) / (1+r)^N - net claims) / diluted shares",
                        {
                            "flows": [
                                book.rows[prefix + f"year_{i}.fcff"]["value"]
                                for i in range(1, cfg.years + 1)
                            ]
                            if flow is not None
                            else None,
                            "r": rate,
                            "g": g,
                            "claims": bridge,
                            "shares": cfg.diluted_shares,
                        },
                        "USD/share",
                        sensitivity,
                        "Invalid perpetuity spread" if bad else None,
                    )


def sensitivity(flows, r, g, claims, shares):
    ev = sum(x / (1 + r) ** t for t, x in enumerate(flows, 1)) + perpetuity(
        flows[-1], r, g
    ) / (1 + r) ** len(flows)
    if ev <= claims:
        raise ValueError("Nonpositive residual equity")
    return (ev - claims) / shares


def evaluate_prices(book, closes):
    """Only historical holdout errors are carried into this separate experiment."""
    from .forecast import HORIZON, WINDOWS, forecast

    cfg = book.cfg
    raw = closes.copy()
    raw.index = raw.index.tz_localize(None)
    result = forecast(raw, pd.Timestamp(cfg.cutoff))
    scores = {}
    for trial in result["trials"]:
        for name, key in ((trial["method"], "model"), ("last close", "baseline")):
            if name in scores:
                continue
            folds = [
                {k: r[k] for k in ("through", "target", "actual", key)}
                for r in trial["folds"]
            ]
            scores[name] = book.add(
                "price_only." + name,
                "mean(abs(predicted terminal close - realized terminal close))",
                {"folds": folds, "prediction": key},
                "USD/share",
                lambda folds, prediction: (
                    sum(abs(f[prediction] - f["actual"]) for f in folds) / len(folds)
                ),
                assume=f"{WINDOWS} expanding chronological tests, {HORIZON} sessions ahead",
                limit="Short raw-price experiment. No model selection or inference of superiority",
            )
    return {
        "mae": scores,
        "failed_fits": result["failures"],
        "first": result["first"],
        "last": result["asOf"],
        "raw_history": result["history"],
    }


def value(p, cfg, market=None, *, evaluate=False):
    if p["symbol"] != cfg.symbol or datetime.fromisoformat(p["as_of"]) > cfg.cutoff:
        raise ValueError("Mismatched symbol or future evidence")
    book = Ledger(p, cfg)
    if (
        not 0
        <= (
            cfg.cutoff.date() - datetime.fromisoformat(p["quarters"][-1]["end"]).date()
        ).days
        <= 155
    ):
        book.block = book.block or "Stale financials"
    t = core(book, p)
    price = asset = benchmark = None
    dates = []
    study = None
    if market is not None:
        closes, panel, raw = market_window(market, cfg)
        book.source["market"] = digest(
            market.to_json(
                orient="split", date_format="iso", date_unit="ns", double_precision=15
            )
        )
        if panel.index[-1] in closes.index:
            price = float(closes.loc[panel.index[-1]])
        dates = [str(d.date()) for d in panel.index]
        asset = None if panel.iloc[:, 0].isna().any() else panel.iloc[:, 0].tolist()
        benchmark = None if panel.iloc[:, 1].isna().any() else panel.iloc[:, 1].tolist()
        if evaluate:
            from .daily import PriceError

            try:
                study = evaluate_prices(book, raw)
            except PriceError as exc:
                study = {"withheld": str(exc), "mae": {}}
    elif evaluate:
        raise ValueError("Price evaluation requires authorized market history")
    beta = book.add(
        "beta",
        "sample covariance(asset returns, benchmark returns) / sample variance(benchmark returns)",
        {"asset": asset, "benchmark": benchmark},
        "x",
        historical_beta,
        assume=f"{cfg.sessions} matching XNYS daily simple total returns, benchmark {cfg.benchmark}",
        limit="Backward-looking OLS slope with intercept. No shrinkage or stability guarantee",
    )
    equity, bridge = multiples(book, p, t, price)
    wacc = capital_cost(book, p, equity, beta)
    discounted(book, t["sales"], wacc, bridge)
    return {
        "version": "aegis-valuation-1",
        "symbol": cfg.symbol,
        "restriction": book.block,
        "evidence": p,
        "assumptions": cfg.model_dump(mode="json"),
        "market_sessions": dates,
        "valuation_date": cfg.cutoff.date().isoformat(),
        "missing_scenarios": not bool(cfg.scenarios),
        "calculations": book.rows,
        "price_experiment": study,
        "input_units": {
            "statements": "absolute USD",
            "share_counts": "shares",
            "market": "USD per share",
            "rates": "fractions except packet ten_year and historical growth percentages",
            "multiples": "times",
            "periods": "fiscal quarters and year-end forecasts",
        },
        "scope": "Private research only",
    }
