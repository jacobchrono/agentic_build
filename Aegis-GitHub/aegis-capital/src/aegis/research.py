"""Prepare a local research notebook. No publication route or public model outputs."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import pandas as pd
from jinja2 import Environment, PackageLoader, StrictUndefined

from .daily import PriceError, csv_prices, fetch_daily
from .public_data import ACCESSION
from .public_sources import ISSUERS
from .reader import news_url, read_feeds

# Sector-specific diligence questions. These are prompts to check, not claims of fact.
QUESTIONS = {
    "Aerospace": "How much of backlog is converting to cash, and what provisions could erode margins?",
    "Automotive": "Are deliveries keeping up with production without larger discounts or financing subsidies?",
    "Banking": "Do net interest margin, credit losses and common equity Tier 1 capital support the earnings trend?",
    "Beverages": "How much of sales growth came from volume versus price, mix and currency?",
    "Consumer electronics": "Is demand supported by unit growth, services or a temporary upgrade cycle?",
    "Consumer products": "Have higher selling prices come at the cost of volumes or market share?",
    "Digital media": "How do audience growth and monetization compare with content and infrastructure spending?",
    "Energy": "What would cash generation look like at flat commodity prices and unchanged production?",
    "Entertainment": "Are recurring subscriber and attendance trends consistent with reported profitability?",
    "Health care": "Which products face patent expirations, pricing pressure or regulatory decisions?",
    "Industrials": "How much of the change reflects acquisitions, divestitures or restructuring?",
    "Internet services": "Do incremental service revenues cover higher infrastructure and depreciation costs?",
    "Machinery": "Are orders and dealer inventories consistent with end-user demand?",
    "Materials": "Can contract pricing offset changes in energy and feedstock costs?",
    "Networking": "Are orders converting into shipments without a buildup in channel inventories?",
    "Restaurants": "Are comparable sales supported by customer traffic or mainly by menu prices?",
    "Retail": "Are comparable sales, inventory turns and markdowns consistent with the margin trend?",
    "Semiconductors": "Do inventory, customer concentration and capacity commitments support the current run rate?",
    "Software": "Are renewals and remaining performance obligations keeping pace with revenue?",
    "Technology services": "Are new contract signings converting into recurring revenue and cash collections?",
    "Telecommunications": "How do churn and subscriber additions compare with capital spending and refinancing needs?",
    "Transportation": "Can yields and utilization offset fuel and labor costs if volumes soften?",
}


def review(c: dict) -> dict:
    """Compare operating results only. Price forecasts never enter the decision tree."""
    t = c["ttm"]
    recent = c["quarterly"][-1]
    growth = t.get("salesGrowth")
    margin = t.get("marginChange")
    cash = t.get("fcf")
    pace = recent.get("salesGrowth")
    if growth is None or margin is None or c["lag"]:
        label = "Reconcile filings"
        case = (
            "The trailing comparison is incomplete. Withhold a directional assessment."
        )
        test = "Check amended filings and any missing quarters against the original statements before comparing years."
    elif t["profit"] <= 0:
        label = "Loss review"
        case = "Trailing net income is nonpositive. Growth alone cannot establish a recovery."
        test = "Look for positive recurring profit and check whether cash collections improve with it."
    elif growth > 0 and margin > 0:
        label = "Growth and margin expansion"
        case = "Revenue grew and more of each sales dollar reached net income."
        test = "Check taxes and one-time gains. The case weakens if growth or margin change turns negative next quarter."
    elif growth <= 0 and margin <= 0:
        label = "Pressure on sales and margin"
        case = "Neither revenue nor net margin improved over the prior year."
        test = "A return to positive revenue growth alongside better margins would challenge this reading."
    elif growth > 0:
        label = "Growth without margin expansion"
        case = "Higher revenue did not improve net margin. Incremental earnings quality needs review."
        test = "Separate one-time costs from recurring expense growth. Check for a margin rebound while sales still grow."
    else:
        label = "Margin recovery only"
        case = "Net margin rose despite flat or lower revenue."
        test = "Check whether savings are repeatable and whether sales growth turns positive."
    watch = []
    if growth is not None and pace is not None:
        diff = pace - growth
        direction = "below" if diff < 0 else "above"
        watch.append(
            f"Latest quarterly revenue growth was {abs(diff):.2f} percentage points {direction} the trailing rate."
            if abs(diff) >= 0.005
            else "Quarterly growth matched the trailing rate to two decimals."
        )
    if c["symbol"] == "JPM":
        watch.append(
            "Bank review requires asset quality and regulatory capital. Generic free cash flow is excluded."
        )
    elif cash is not None and t["profit"] > 0:
        watch.append(
            f"Free cash flow was {100 * cash / t['profit']:.1f}% of net income. Check working capital and investment timing before extrapolating."
        )
    elif cash is not None:
        watch.append(
            "Review funding needs and the cash flow statement before interpreting the net loss."
        )
    else:
        watch.append("A comparable trailing cash flow check is unavailable.")
    return {
        "label": label,
        "case": case,
        "test": test,
        "watch": " ".join(watch),
        "question": QUESTIONS[c["sector"]],
    }


def chart_points(model):
    """Last 40 closes and five-session fan, with a common linear dollar scale."""
    history = model["history"][-40:]
    path = model["path"]
    low = min(*history, *(r["lower"] for r in path))
    high = max(*history, *(r["upper"] for r in path))

    def points(values, start=0):
        return " ".join(
            f"{14 * i},{139 - 128 * (v - low) / (high - low):.2f}"
            for i, v in enumerate(values, start)
        )

    return {
        "high": high,
        "low": low,
        "actual": points(history),
        "projection": points([history[-1]] + [r["median"] for r in path], 39),
        "range": points([history[-1]] + [r["upper"] for r in path], 39)
        + " "
        + " ".join(reversed(points([r["lower"] for r in path], 40).split())),
    }


def render(
    snapshot: dict, models: dict, errors: dict, stamp: str, digest: str, feeds=None
) -> str:
    rows = []
    for c in snapshot["issuers"]:
        s = c["symbol"]
        if s not in ISSUERS or c["cik"] != ISSUERS[s][0]:
            raise ValueError("Review issuer mapping")
        evidence = []
        for r in reversed(c["quarterly"][-8:] + c["annual"][-2:]):
            acc = r["id"]
            if not ACCESSION.fullmatch(acc):
                raise ValueError("Invalid reference")
            evidence.append(
                {
                    "label": r["label"] + " " + r["end"],
                    "url": f"https://www.sec.gov/Archives/edgar/data/{int(c['cik'])}/{acc.replace('-', '')}/{acc}-index.htm",
                }
            )
        model = models.get(s)
        rows.append(
            {
                "c": c,
                "review": review(c),
                "articles": (feeds or {}).get(s, []),
                "news_url": news_url(s),
                "evidence": evidence,
                "model": model,
                "chart": chart_points(model) if model else None,
                "status": errors.get(
                    s, "No authorized daily series supplied for this company."
                ),
            }
        )
    rows.sort(key=lambda r: (r["model"] is None, r["c"]["symbol"]))
    template = Environment(
        loader=PackageLoader("aegis", "."), autoescape=True, undefined=StrictUndefined
    ).get_template("research.html")
    return template.render(
        rows=rows,
        count=len(models),
        stamp=stamp,
        asof=snapshot["asOf"][:10],
        digest=digest,
    )


BATCH_SIZE = 20


def batch_symbols(number):
    """Stable slices of the current selected universe, one batch per invocation."""
    start = (number - 1) * BATCH_SIZE
    return sorted(ISSUERS)[start : start + BATCH_SIZE]


def generate(symbols, key, csv, now, snapshot_bytes, personal_reader=False):
    from .forecast import forecast

    snapshot = json.loads(snapshot_bytes)
    models, errors = {}, {}
    histories = {}
    if csv:
        raw = csv.read_bytes()
        histories = csv_prices(raw)
        symbols = sorted(histories)
        file_hash = hashlib.sha256(raw).hexdigest()
    for i, s in enumerate(symbols):
        if not histories and i:
            time.sleep(12)
        try:
            if histories:
                series, sha, source = histories[s], file_hash, "Local CSV"
            else:
                series, sha = fetch_daily(s, key)
                source = "Alpha Vantage daily" + (
                    " · IBM demo" if key == "demo" else ""
                )
        except PriceError as error:
            errors[s] = str(error)
            # Stop on provider rejection. Avoid repeated calls after a quota error.
            for rest in symbols[i + 1 :]:
                errors[rest] = "Skipped after provider failure."
            break
        try:
            models[s] = {**forecast(series, now), "hash": sha, "source": source}
        except PriceError as error:
            errors[s] = str(error)
    feeds = read_feeds(ISSUERS, now.to_pydatetime()) if personal_reader else None
    digest = hashlib.sha256(snapshot_bytes).hexdigest()
    return (
        render(snapshot, models, errors, now.isoformat(), digest, feeds),
        len(models),
        errors,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Build a private, filing-based research view"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true", help="Filing reviews only")
    mode.add_argument(
        "--demo-ibm", action="store_true", help="Use Alpha Vantage’s IBM example online"
    )
    mode.add_argument(
        "--online",
        metavar="TICKERS",
        help="Comma-separated tickers for authorized private use",
    )
    mode.add_argument(
        "--batch",
        type=int,
        choices=range(1, (len(ISSUERS) - 1) // BATCH_SIZE + 2),
        help="One alphabetical API batch for authorized private use",
    )
    mode.add_argument("--csv", type=Path, help="Permitted local raw USD daily CSV")
    parser.add_argument(
        "--personal-reader",
        action="store_true",
        help="Include Google News RSS in a personal, noncommercial report",
    )
    args = parser.parse_args()
    if args.personal_reader and args.offline:
        parser.error("The personal RSS reader needs a network-enabled mode")
    root = Path(__file__).resolve().parents[2]
    snapshot = root.parents[1] / "docs/snapshot.json"
    if not (root / "pyproject.toml").is_file() or not snapshot.is_file():
        parser.error("Run from the Git checkout with uv run aegis-research")
    symbols, key = [], None
    if args.demo_ibm:
        symbols, key = ["IBM"], "demo"
    elif args.online is not None or args.batch:
        symbols = (
            batch_symbols(args.batch)
            if args.batch
            else [s.strip().upper() for s in args.online.split(",")]
        )
        if (
            not set(symbols) <= ISSUERS.keys()
            or len(set(symbols)) != len(symbols)
            or len(symbols) > BATCH_SIZE
        ):
            parser.error("Choose up to 20 distinct covered tickers per request")
        key = os.getenv("ALPHAVANTAGE_API_KEY")
        if not key:
            parser.error("ALPHAVANTAGE_API_KEY is missing from the environment")
    now = pd.Timestamp.now(tz="UTC")
    try:
        html, count, errors = generate(
            symbols, key, args.csv, now, snapshot.read_bytes(), args.personal_reader
        )
    except (PriceError, OSError) as error:
        parser.error(str(error))
    target = root / "outputs" / "research" / now.strftime("%Y%m%dT%H%M%S%fZ")
    if target.resolve() != target:
        parser.error("Unsafe output directory")
    target.mkdir(parents=True, mode=0o700, exist_ok=False)
    output = target / "index.html"
    output.write_text(html, encoding="utf-8")
    print(f"Private draft · {count} forecasts · {output}")
    for symbol, reason in errors.items():
        print(symbol, reason)
    if errors:
        raise SystemExit(1)
