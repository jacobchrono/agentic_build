"""Demo drivers are percentages. No inference or external providers."""

import numpy as np
import pandas as pd

from .finance import perpetuity
from .valuation import sensitivity


def ratio(n, d):
    return float(n / d) if d > 0 else None


def describe(a, p, m):
    x = a.iloc[-1]
    price = p.close.iloc[-1]
    cap = price * x.shares
    net = x.debt - x.cash
    ev = cap + net
    r = p.adjusted.pct_change()
    b = m.benchmark.pct_change()
    beta = r.reset_index(drop=True).cov(b) / b.var()
    return {
        "security": x.security,
        "name": x["name"],
        "sector": x.sector,
        "price": price,
        "revenue": x.revenue,
        "growth": x.revenue / a.revenue.iloc[-2] - 1,
        "cagr": (x.revenue / a.revenue.iloc[0]) ** 0.25 - 1,
        "gross": x.gross / x.revenue,
        "margin": x.ebitda / x.revenue,
        "operating": x.ebit / x.revenue,
        "net_margin": x.profit / x.revenue,
        "roe": ratio(x.profit, x.equity),
        "roa": x.profit / x.assets,
        "roic": ratio(x.ebit * 0.76, x.equity + net),
        "conversion": ratio(x.ocf, x.profit),
        "fcf_margin": x.fcf / x.revenue,
        "leverage": ratio(net, x.ebitda),
        "debt_equity": ratio(x.debt, x.equity),
        "coverage": ratio(x.ebit, x.interest),
        "current": (x.cash + x.receivable + x.inventory + x.other_current)
        / (x.short_debt + x.payable + x.accrued),
        "working": x.receivable
        + x.inventory
        + x.other_current
        - x.payable
        - x.accrued
        - x.other_liabilities,
        "beta": beta,
        "volatility": r.std() * np.sqrt(252),
        "market_cap": cap,
        "net_debt": net,
        "EV_sales": ev / x.revenue,
        "EV_EBITDA": ratio(ev, x.ebitda),
        "PE": ratio(cap, x.profit),
        "PB": ratio(cap, x.equity),
        "P_FCF": ratio(cap, x.fcf),
        "yield_div": x.dividends / cap,
    }


def defaults(x, d, rate):
    cost = rate + max(0.5, d["beta"]) * 0.055
    weight = x.debt / (d["market_cap"] + x.debt)
    debt = rate + 0.024
    w = 100 * ((1 - weight) * cost + weight * debt * 0.76)
    return {
        "growth": round(np.clip(d["cagr"] * 100, -3, 18), 2),
        "margin": round(max(9, d["margin"] * 100), 2),
        "wacc": round(max(6, w), 2),
        "terminal": 2,
        "capex": round(100 * x.capex / x.revenue, 2),
        "tax": 24,
        "depreciation": round(100 * x.depreciation / x.revenue, 2),
        "working": 10.5,
        "repay": 2,
        "interest": round(debt * 100, 2),
        "shares": round(x.shares, 5),
        "equity_cost": round(cost * 100, 3),
        "debt_weight": round(weight * 100, 3),
    }


def model(x, d, inputs):
    u = {k: v / 100 for k, v in inputs.items()}
    w, g = u["wacc"], u["terminal"]
    if (
        not 0 < w <= 1
        or not -1 < g < w
        or inputs["shares"] <= 0
        or not -1 < u["growth"] <= 1
        or any(
            not 0 <= u[k] <= 1
            for k in (
                "tax",
                "repay",
                "interest",
                "working",
                "capex",
                "depreciation",
                "margin",
            )
        )
    ):
        raise ValueError(
            "Check positive shares, driver ranges and WACC above terminal growth."
        )
    rows = []
    sales = x.revenue
    debt = x.debt
    cash = x.cash
    for year in range(1, 6):
        delta = sales * u["growth"] * u["working"]
        sales *= 1 + u["growth"]
        eb = sales * u["margin"]
        dep = sales * u["depreciation"]
        ebit = eb - dep
        interest = debt * u["interest"]
        profit = ebit - interest - max(0, ebit - interest) * u["tax"]
        investment = sales * u["capex"]
        flow = ebit - max(0, ebit) * u["tax"] + dep - investment - delta
        repayment = debt * u["repay"]
        debt -= repayment
        cash += profit + dep - investment - delta - repayment
        rows.append(
            {
                "year": x.period.year + year,
                "revenue": sales,
                "ebitda": eb,
                "depreciation": dep,
                "ebit": ebit,
                "interest": interest,
                "profit": profit,
                "eps": profit / inputs["shares"],
                "capex": investment,
                "change_wc": delta,
                "debt": debt,
                "cash": cash,
                "fcff": flow,
                "pv": flow / (1 + w) ** year,
            }
        )
    flows = [r["fcff"] for r in rows]

    def value(r, t):
        try:
            return sensitivity(flows, r, t, d["net_debt"], inputs["shares"])
        except ValueError:
            return None

    tv = perpetuity(flows[-1], w, g) if flows[-1] > 0 else None
    pv = sum(r["pv"] for r in rows)
    ev = pv + tv / (1 + w) ** 5 if tv else None
    price = value(w, g)
    grid = [
        {
            "WACC %": round(r * 100, 2),
            **{f"{t * 100:.2f}%": value(r, t) for t in g + np.arange(-2, 3) * 0.005},
        }
        for r in w + np.arange(-2, 3) * 0.01
    ]
    return {
        "inputs": inputs,
        "forecast": rows,
        "grid": grid,
        "bridge": {
            "pv_flows": pv,
            "terminal": tv,
            "pv_terminal": ev - pv if ev else None,
            "enterprise": ev,
            "net_debt": d["net_debt"],
            "equity": ev - d["net_debt"] if ev else None,
            "shares": inputs["shares"],
            "market": d["price"],
            "fair": price,
            "upside_pct": 100 * (price / d["price"] - 1) if price else None,
        },
    }


def scenarios(x, d, rate):
    base = defaults(x, d, rate)
    result = {}
    for label, j in zip(["Bear", "Base", "Bull"], [-1, 0, 1]):
        u = base.copy()
        for k, step in {
            "growth": 5,
            "margin": 4,
            "wacc": -2,
            "terminal": 0.5,
            "capex": -1,
        }.items():
            u[k] += step * j
        result[label] = model(x, d, u)
    return result


def bond(d, asof, rate, spread, years, shock=0):
    risk = 2 if (d["leverage"] or 0) > 5 else 1 if d["net_margin"] < 0.04 else 0
    coupon = 0.045 + 0.012 * risk
    premium = spread + 0.025 * risk + 0.001 * years
    y = rate + premium + shock / 10000
    times = np.arange(1, years * 2 + 1) / 2
    flows = np.full(len(times), coupon * 500)
    flows[-1] += 1000
    pv = flows / (1 + y / 2) ** (2 * times)
    price = pv.sum()
    duration = (times @ pv) / price
    return {
        "security": d["security"],
        "id": d["security"] + "-" + str(years),
        "issued": str(asof.date()),
        "maturity": str((asof + pd.DateOffset(years=years)).date()),
        "rating": ["A", "BB", "CCC"][risk],
        "seniority": "Senior unsecured",
        "callable": False,
        "face": 1000,
        "frequency": 2,
        "coupon": coupon,
        "accrued": 0,
        "benchmark": rate,
        "spread": premium,
        "shock_bp": shock,
        "ytm": y,
        "price": price,
        "duration": duration,
        "modified": duration / (1 + y / 2),
        "convexity": ((times * (times + 0.5)) @ pv) / price / (1 + y / 2) ** 2,
    }
