"""Fictional calendar-year issuers. USD millions and millions of shares."""

import numpy as np
import pandas as pd

from .providers import fixtures

NAMES = [
    "Meridian Cloud Systems",
    "Summit Energy Resources",
    "Evergreen Consumer Group",
    "Atlas Ridge Manufacturing",
    "Vertex Semiconductor",
    "Northstar Therapeutics",
    "Ironbridge Logistics",
    "Redstone Communications",
    "BluePeak Retail",
    "Harborstone Financial Software",
    "Canyon Analytics",
    "Boreal Fuels",
    "Juniper Foods",
    "Tidewater Machinery",
    "Ion Circuitry",
    "Lattice Medical",
    "Fjord Transit",
    "Aurora Fiber",
    "Copper Apparel",
    "Iris Ledger",
    "Kite Applications",
    "Prairie Wind",
    "Clover Home",
    "Birch Tools",
    "Halo Chipworks",
    "Pine Diagnostics",
    "Delta Freight",
    "Lake Wireless",
    "Orchard Outfitters",
    "Summit Payroll",
]
SECTORS = [
    "Software",
    "Energy",
    "Staples",
    "Industrials",
    "Hardware",
    "Healthcare",
    "Transport",
    "Telecom",
    "Retail",
]
FLOW = [
    "revenue",
    "cogs",
    "gross",
    "rd",
    "sga",
    "expenses",
    "ebitda",
    "depreciation",
    "ebit",
    "interest",
    "pretax",
    "tax",
    "profit",
    "sbc",
    "working_change",
    "ocf",
    "capex",
    "investing",
    "repayment",
    "issuance",
    "dividends",
    "buyback",
    "financing",
    "change",
    "fcf",
]
EVENTS = {
    80: "Correction",
    310: "Recovery",
    510: "Rate hike",
    620: "Slowdown",
    740: "Technology rally",
    850: "Oil supply shock",
    970: "Credit widening",
    1100: "Earnings surprise",
}


def generate(seed, asof):
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(asof, tz="UTC").normalize()
    days = pd.bdate_range(end - pd.DateOffset(years=5) + pd.Timedelta(days=1), end)
    n = len(days)
    e = np.arange(n)
    m = rng.normal(0.00032, 0.008, n)
    m[80:90] -= 0.018
    m[310:330] += 0.006
    m[620:640] -= 0.004
    rate = 0.025 + 0.015 * (e >= 510) + 0.003 * np.sin(e / 100)
    macro = pd.DataFrame(
        {
            "session": days,
            "benchmark": 100 * np.exp(m.cumsum()),
            "short": rate - 0.005,
            "long": rate,
            "spread": 0.012 + 0.012 * ((e >= 970) & (e < 1040)),
            "inflation": 0.025 + 0.02 * np.sin(e / 200),
            "gdp": 0.023 - 0.04 * ((e >= 620) & (e < 760)),
            "oil": 65 + 10 * np.sin(e / 60) + 18 * (e >= 850),
            "event": [EVENTS.get(j, "") for j in e],
        }
    )
    sectors = {}
    prices = []
    reports = []
    for i, name in enumerate(NAMES):
        sector = SECTORS[i % 9]
        key = f"LAB-{i + 1:02}"
        if sector not in sectors:
            sectors[sector] = (
                m
                + rng.normal(0, 0.004, n)
                + (
                    0.006 * ((e >= 740) & (e < 760))
                    if sector in ("Software", "Hardware")
                    else 0
                )
                + (0.07 * (e == 850) if sector == "Energy" else 0)
            )
        growth = [0.16, 0.05, 0.034, 0.045, 0.11, 0.14, 0.05, 0.012, 0.065][
            i % 9
        ] + rng.uniform(-0.025, 0.025)
        margin = [0.26, 0.18, 0.17, 0.19, 0.24, 0.21, 0.16, 0.22, 0.09][i % 9]
        base = rng.uniform(100, 600)
        cash = base * (3 if i == 10 else 1.7)
        debt = base * (4 if i in (7, 16) else 0.85)
        shares = base * 0.35
        ppe = base * 2
        wc = base * 0.42
        retained = 0
        capital = cash + ppe + wc + base * 0.3 - debt
        ends = pd.date_range(end=end - pd.Timedelta(days=45), periods=20, freq="QE")
        for q, date in enumerate(ends):
            cycle = np.sin(q * 0.68) * (
                0.13 if sector in ("Hardware", "Energy") else 0.02
            )
            sales = (
                base
                * (1 + growth) ** (q / 4)
                * (1 + cycle + rng.normal(0, 0.013))
                * (1.3 if sector == "Retail" and date.quarter == 4 else 1)
            )
            mar = margin + cycle * 0.3 + (0.002 * q if i == 0 else 0)
            if i == 5:
                mar = -0.09 + 0.005 * q
            if i == 16:
                mar = 0.19 - 0.008 * q
            if i == 21:
                mar = -0.04 + 0.014 * q
            rd = sales * (0.33 if i == 5 else 0.06)
            sga = 0.14 * sales
            eb = sales * mar
            dep = ppe * 0.02
            capex = sales * (0.09 if sector in ("Transport", "Telecom") else 0.05)
            ppe += capex - dep
            interest = debt * (0.024 + rate[days.searchsorted(date)]) / 4
            pretax = eb - dep - interest
            tax = max(0, pretax) * 0.24
            profit = pretax - tax
            sbc = 0.008 * sales
            delta = 0.42 * sales - wc
            wc += delta
            ocf = profit + dep + sbc - delta
            payout = max(0, profit) * (0.65 if sector == "Staples" else 0.16)
            repay = debt * 0.004
            issue = max(0, base * 0.25 - (cash + ocf - capex - payout - repay))
            debt += issue - repay
            financing = issue - repay - payout
            opening = cash
            cash += ocf - capex + financing
            retained += profit - payout
            capital += sbc
            assets = cash + ppe + 0.62 * sales + 0.3 * base
            reports.append(
                {
                    "security": key,
                    "issuer": "SYN" + str(i),
                    "name": name,
                    "sector": sector,
                    "period": date,
                    "available_at": date + pd.Timedelta(days=45),
                    "currency": "USD",
                    "revenue": sales,
                    "cogs": sales - eb - rd - sga,
                    "gross": eb + rd + sga,
                    "rd": rd,
                    "sga": sga,
                    "expenses": rd + sga + dep,
                    "ebitda": eb,
                    "depreciation": dep,
                    "ebit": eb - dep,
                    "interest": interest,
                    "pretax": pretax,
                    "tax": tax,
                    "profit": profit,
                    "shares": shares,
                    "diluted": shares * 1.02,
                    "eps": profit / shares,
                    "cash": cash,
                    "receivable": 0.34 * sales,
                    "inventory": 0.22 * sales,
                    "other_current": 0.06 * sales,
                    "ppe": ppe,
                    "goodwill": 0.2 * base,
                    "intangible": 0.1 * base,
                    "assets": assets,
                    "payable": 0.13 * sales,
                    "accrued": 0.05 * sales,
                    "other_liabilities": 0.02 * sales,
                    "short_debt": 0.1 * debt,
                    "long_debt": 0.9 * debt,
                    "debt": debt,
                    "liabilities": debt + 0.2 * sales,
                    "retained": retained,
                    "capital": capital,
                    "equity": capital + retained,
                    "opening": opening,
                    "sbc": sbc,
                    "working_change": delta,
                    "ocf": ocf,
                    "capex": capex,
                    "investing": -capex,
                    "repayment": repay,
                    "issuance": issue,
                    "dividends": payout,
                    "buyback": 0,
                    "financing": financing,
                    "change": cash - opening,
                    "fcf": ocf - capex,
                }
            )
        returns = sectors[sector] + rng.normal(growth / 850, 0.009, n)
        if i == 0:
            returns[1100] += 0.09
        adj = 12 * np.exp(returns.cumsum())
        div = np.zeros(n)
        for r in reports[-20:]:
            div[days.searchsorted(r["available_at"])] = r["dividends"] / shares
        close = adj * (1 + np.cumsum((div / adj)[::-1])[::-1] - div / adj)
        op = close * np.exp(rng.normal(0, 0.004, n))
        prices.append(
            pd.DataFrame(
                {
                    "security": key,
                    "session": days,
                    "available_at": days + pd.Timedelta(hours=22),
                    "open": op,
                    "high": np.maximum(op, close) * 1.008,
                    "low": np.minimum(op, close) * 0.992,
                    "close": close,
                    "adjusted": adj,
                    "volume": rng.integers(50000, 950000, n),
                    "currency": "USD",
                    "dividend": div,
                    "market_cap": shares * close,
                    "sector_index": 100 * np.exp(sectors[sector].cumsum()),
                }
            )
        )
    return pd.DataFrame(reports), pd.concat(prices, ignore_index=True), macro


def annual(f):
    a = f.iloc[3::4].copy()
    for col in FLOW:
        a[col] = f[col].rolling(4).sum().loc[a.index]
    a["opening"] = f.opening.iloc[::4].values
    a["eps"] = a.profit / a.shares
    return a


def frames(f, p, m):
    ids = f.drop_duplicates("security").copy()
    ids["effective"] = ids["available_at"] = p.session.min()
    ids["until"] = pd.Series(pd.NaT, index=ids.index, dtype="datetime64[ns, UTC]")
    ids["index_id"] = "LAB"
    macro = m.melt(
        "session",
        ["long", "short", "spread", "gdp", "inflation", "oil", "benchmark"],
        "series",
        "rate",
    )
    macro["observation"] = macro["available_at"] = macro.session
    return {
        k: x[list(cols)]
        for (k, cols), x in zip(
            fixtures().items(), [ids, ids, p, f, macro], strict=True
        )
    }
