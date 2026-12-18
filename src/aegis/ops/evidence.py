"""Freeze SEC/Treasury data and calculate a reproducible equity cash-yield sensitivity."""

import json
import math
import re
from datetime import UTC, datetime

from ..company import trailing
from ..financial import evidence_status
from ..paths import SNAPSHOT
from ..public_data import ACCESSION, iso
from ..public_sources import ISSUERS, endpoints
from ..valuation import restriction, statements
from .store import digest


def packet(symbol, snapshot=SNAPSHOT, price=None):
    raw = json.loads(snapshot.read_bytes())
    allow = endpoints(int(raw["asOf"][:4]))
    private = symbol not in ISSUERS
    if private:
        from .coverage import load, urls

        issuer, refs, stamp = load(symbol)
        raw["sources"].update(refs)
        raw["asOf"] = stamp
        allow.update(urls(symbol, issuer["cik"]))
    else:
        issuer = next(c for c in raw["issuers"] if c["symbol"] == symbol)
    q = issuer["quarterly"][-1]
    if (not private and issuer["cik"] != ISSUERS[symbol][0]) or issuer[
        "ttm"
    ] != trailing(issuer["quarterly"], issuer["lag"]):
        raise ValueError("Mapping or trailing totals changed")
    recent = issuer["quarterly"][-8:]
    for row in recent:
        if (
            not ACCESSION.fullmatch(row["id"])
            or row["filed"] > raw["asOf"][:10]
            or row["end"] > row["filed"]
        ):
            raise ValueError("Unverified period")
        if "fcf" in row and row["fcf"] != row["ocf"] - row["capex"]:
            raise ValueError("FCF reconciliation failed")
    curve = raw["rates"][-1]
    sources = {"listing": refs["listing"]} if private else {}
    for name in [symbol + "-sub", symbol + "-facts", curve[0][:4]]:
        ref = raw["sources"][name]
        if ref["url"] != allow[name] or not re.fullmatch("[0-9a-f]{64}", ref["sha256"]):
            raise ValueError("Unverified source")
        sources[name] = ref
    if price and (
        price["symbol"] != symbol
        or not math.isfinite(price["close"])
        or price["close"] <= 0
        or not re.fullmatch("[0-9a-f]{64}", price["sha256"])
    ):
        raise ValueError("Invalid price evidence")
    t = issuer["ttm"]
    if t:
        for k in ["profit", "sales", "fcf"]:
            if k in t and t[k] != sum(row[k] for row in recent[-4:]):
                raise ValueError("TTM reconciliation failed")
    shares = issuer.get("coverShares")
    if shares and (
        shares["id"] != q["id"]
        or not q["end"] <= shares["date"] <= q["filed"]
        or shares["value"] <= 0
    ):
        raise ValueError("Invalid share evidence")
    return {
        "symbol": symbol,
        "cik": issuer["cik"],
        **({"experimental": True} if private else {}),
        "as_of": raw["asOf"],
        "sources": sources,
        "sector": issuer["sector"],
        "sic": issuer["profile"].get("sic"),
        "industry": issuer["profile"].get("industry"),
        "ttm": t,
        "statement_quality": evidence_status(recent, t),
        "quarters": recent,
        "shares": shares,
        "price": price,
        "reports": issuer["profile"]["reports"],
        "yield_date": curve[0],
        "ten_year": curve[1 + raw["tenors"].index("10YEAR")],
    }


def valuation(p):
    """Illustrative static FCF capitalization. No projected sales or terminal growth."""
    cash = p["ttm"].get("fcf")
    price = p["price"]
    shares = p["shares"]
    if not price or not shares or not cash or cash < 0 or restriction(p):
        return {"available": False}
    per_share = cash / shares["value"]
    hurdle = p["ten_year"] + 2
    return {
        "available": True,
        "close": price["close"],
        "fcf_yield_pct": round(100 * per_share / price["close"], 2),
        "assumed_yield_pct": hurdle,
        "stress_usd": round(0.8 * per_share / ((hurdle + 1) / 100), 2),
        "base_usd": round(per_share / (hurdle / 100), 2),
        "upside_usd": round(1.1 * per_share / ((hurdle - 1) / 100), 2),
    }


def vetoes(p, now=None):
    date = (now or datetime.now(UTC)).date()
    blocks = []
    if p.get("experimental"):
        blocks.append("Private coverage pending issuer review")
    if p.get("trigger") and p["trigger"]["accepted"] > p["as_of"]:
        blocks.append("New filing awaiting reconciliation")

    def stale(key, days):
        return not 0 <= (date - iso(key[:10])).days <= days

    if (
        stale(p["as_of"], 7)
        or stale(p["yield_date"], 7)
        or stale(p["quarters"][-1]["end"], 155)
    ):
        blocks.append("Stale or future evidence")
    if not p["ttm"] or p["ttm"].get("salesGrowth") is None:
        blocks.append("Incomplete fiscal comparison")
    if not valuation(p)["available"]:
        blocks.append("Cash yield valuation unavailable")
    if p["price"] and (
        stale(p["price"]["date"], 4) or p["price"].get("drawdown_pct", -100) < -35
    ):
        blocks.append("Price freshness or drawdown limit")
    if p["shares"] and stale(p["shares"]["date"], 135):
        blocks.append("Stale share count")
    if any(
        not stale(r["filed"], 30) and set(r["items"]) & {"1.03", "4.02", "3.01"}
        for r in p["reports"]
    ):
        blocks.append("Material filing requires investigation")
    return blocks


def evidence_tools(p):
    """The only values callable by specialists. No arbitrary URLs, paths, SQL or prompts."""
    q = p["quarters"][-1]
    t = p["ttm"]
    v = valuation(p)
    # Only new packets opt into the extra calculated fields. Old traces replay unchanged.
    metrics = {}
    if "sic" in p and t and not restriction(p):
        totals = statements(p)
        metrics = {
            "ttm_capex_usd": totals["capex"],
            "ttm_operating_income_usd": totals["op"],
            "ttm_operating_margin_pct": 100 * totals["op"] / totals["sales"]
            if totals["op"] is not None
            else None,
        }
    return {
        "quarter": {
            k: q.get(k)
            for k in (
                "end",
                "id",
                "sales",
                "profit",
                "profitMargin",
                "salesGrowth",
                "profitGrowth",
            )
        },
        "quality": {
            **({"statement_quality": p["statement_quality"]} if "statement_quality" in p else {}),
            "period": q["end"],
            "filed": q["filed"],
            "quarter_count": len(p["quarters"]),
            "ttm_reconciled": bool(t),
        },
        "fundamentals": {
            "ttm_growth_pct": t.get("salesGrowth"),
            "margin_change_pp": t.get("marginChange"),
            "latest_growth_pct": q.get("salesGrowth"),
            "cash_flow_usd": t.get("fcf"),
            **metrics,
        },
        "liquidity": {
            "current_ratio": q.get("currentRatio"),
            "cash_usd": q.get("cash"),
            "long_term_debt_usd": q.get("debt"),
        },
        "valuation": v,
        "stress": {
            "cash_flow_shock_pct": -20,
            "yield_shock_pp": 1,
            "stress_usd": v.get("stress_usd"),
            "reference_usd": v.get("close"),
        },
        "rates": {"date": p["yield_date"], "ten_year_pct": p["ten_year"]},
        "filings": [
            {"filed": x["filed"], "items": x["items"]} for x in p["reports"][:3]
        ],
        "price_risk": {
            k: (p["price"] or {}).get(k)
            for k in [
                "drawdown_pct",
                "date",
                "volatility_pct",
                "models_beating_baseline",
            ]
        },
        "controls": {
            "blocks": vetoes(p),
            "human_review_required": True,
            "execution": False,
        },
        "audit": {
            "source_count": len(p["sources"]),
            "filing": q["id"],
            "ttm_reconciled": bool(t),
            "snapshot": digest(p)[:12],
        },
    }


def price_evidence(symbol, series, source, sha, now):
    """Do not send licensed series to inference. Calculate diagnostics locally."""
    import numpy as np

    from ..forecast import forecast

    if series.name != symbol:
        raise ValueError("Mismatched price series")
    model = forecast(series, now)
    prices = np.asarray(model["history"])
    return {
        "symbol": symbol,
        "date": model["asOf"],
        "close": model["last"],
        "source": source,
        "sha256": sha,
        "drawdown_pct": round(
            100 * (prices / np.maximum.accumulate(prices) - 1).min(), 2
        ),
        "volatility_pct": round(
            100 * np.std(np.diff(np.log(prices)), ddof=1) * np.sqrt(252), 2
        ),
        "models_beating_baseline": sum(
            x["mae"] < x["baselineMae"] for x in model["trials"]
        ),
        "tests": [
            {"model": x["method"], "mae": x["mae"], "baseline": x["baselineMae"]}
            for x in model["trials"]
        ],
    }


def review_issues(artifact, packet):
    """No self-authored numbers in opinion fields. Surface raw replies only in trace."""
    issues = list(artifact.get("vetoes", []))
    if not artifact.get("reviews"):
        return issues + ["Missing review record"]
    issues.extend(vetoes(packet))
    metrics = artifact["metrics"]
    if metrics.get("valuation") != valuation(packet) or artifact.get(
        "evidence"
    ) != digest(packet):
        issues.append("Metric or source discrepancy")
    if artifact.get("version") == "committee-4":
        from .claims import record

        rows = {**artifact["reviews"], "report": artifact["report"]}
        research = record(rows, metrics)
        if artifact["research"] != research:
            issues.append("Research record mismatch")
        for flags in research["flags"].values():
            issues.extend(flags)
    text_fields = (
        "conclusion",
        "thesis",
        "invalidation",
        "reason",
        "rationale",
        "question",
    )
    for stage, row in artifact["reviews"].items():
        if any(re.search(r"[0-9%$]", row.get(key, "")) for key in text_fields):
            issues.append(f"Unverified numerical claim in {stage}")
        if "source" in row and digest(metrics.get(row["source"])) != row.get(
            "evidence_hash"
        ):
            issues.append(f"Unverified evidence for {stage}")
    if re.search(r"[0-9%$]", artifact["summary"]):
        issues.append("Unverified numerical claim in summary")
    return list(dict.fromkeys(issues))
