"""Read-only by default. There is no connected mode."""

import argparse
import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from . import bonds
from .financial import fresh, ingest, inspect_capture, lineage, stamp
from .paths import SNAPSHOT, outside_project


def bond_sample():
    data = json.loads(SNAPSHOT.with_name("bonds.json").read_bytes())
    if data["asOf"] != bonds.AS_OF or data["sources"] != {
        k: {"url": bonds.BASE + path, "sha256": sha}
        for k, (path, sha) in bonds.SOURCES.items()
    }:
        raise ValueError("unrecognized bond sources")
    return data


def plan(report):
    requests = {}
    if report["curve"] != "within window":
        requests[report["cutoff"][:4]] = "Treasury review"
    if report["capture"] != "within window":
        requests["listing"] = "issuer review"
    for sym, item in report["companies"].items():
        c = item["coverage"]
        if c["statement"] != "within window" or report["capture"] != "within window":
            requests[sym + "-sub"] = "inspect filings before requesting facts"
    return {
        "dry_run": True,
        "requests_sent": 0,
        "cost": 0,
        "proposed": requests,
        "initial_requests": len(requests),
        "conditional_facts": sum(k.endswith("-sub") for k in requests),
        "authorization": "required before capture; inspect unresolved exceptions locally",
    }


def output(db, report, action, symbol, metric):
    common = {k: v for k, v in report.items() if k != "companies"}
    companies = report["companies"]
    if symbol and symbol not in companies:
        raise ValueError("unknown symbol")
    group = {symbol: companies[symbol]} if symbol else companies
    coverage = [c["coverage"] for c in group.values()]
    if action == "forecast":
        from .operating_forecast import operating_forecast

        return operating_forecast(report, symbol)
    if action == "ratios":
        from .analytics import ratios

        return ratios(report, symbol)
    if action in ("analyze", "issues"):
        from .performance import performance

        return performance(report, symbol, issues=action == "issues")
    if action == "refresh":
        return common | plan(report)
    if action == "coverage":
        return common | {"coverage": coverage}
    if action == "quality":
        return common | {"exceptions": {s: c["quality"] for s, c in group.items()}}
    if action == "freshness":
        return common | {
            "statements": {r["symbol"]: [r["latest"], r["statement"]] for r in coverage}
        }
    if action == "lineage":
        return common | lineage(db, report, symbol, metric)
    if action == "company":
        return common | {"company": coverage[0], "sources": group[symbol]["sources"]}
    if action == "history":
        return common | group[symbol]
    if action == "financials":
        c = group[symbol]
        return common | {
            "coverage": coverage[0],
            "annual": c["annual"][-1],
            "quarter": c["quarterly"][-1],
            "quality": c["quality"],
        }
    sid = report["vintage"]
    counts = {
        table: db.execute(
            f"select count(*) from {table} where vintage=?", [sid]
        ).fetchone()[0]
        for table in (
            "companies",
            "listings",
            "periods",
            "facts",
            "validated_facts",
            "curves",
            "exceptions",
            "evidence_sources",
        )
    }
    result = common | {
        "rows": counts,
        "annual": sum(r["annual"] for r in coverage),
        "quarterly": sum(r["quarters"] for r in coverage),
        "prices": "no real price series in capture",
        "ttm_ready": sum(r["ttm_ready"] for r in coverage),
        "withheld": {r["symbol"]: r["withheld"] for r in coverage if r["withheld"]},
        "stale_statements": sum(r["statement"] != "within window" for r in coverage),
        "missing_cells": sum(r["missing_cells"] for r in coverage),
        "expected_cells": sum(r["expected_cells"] for r in coverage),
        "error_events": sum(r["errors"] for r in coverage),
        "warning_events": sum(r["warnings"] for r in coverage),
        "availability": "capture only; investor release unverified",
    }
    if action == "inventory":
        result["schema"] = db.execute(
            "select table_name,column_name,data_type from information_schema.columns order by table_name,ordinal_position"
        ).fetchall()
    return result


def run(argv):
    parser = argparse.ArgumentParser(prog="aegis data", allow_abbrev=False)
    per_company = ("company", "financials", "history", "lineage")
    parser.add_argument(
        "action",
        choices=(
            *per_company,
            "status",
            "coverage",
            "inventory",
            "freshness",
            "quality",
            "sources",
            "validate",
            "ratios",
            "analyze",
            "forecast",
            "issues",
            "refresh",
            "build",
        ),
    )
    parser.add_argument("symbol", nargs="?", type=str.upper)
    parser.add_argument("metric", nargs="?")
    parser.add_argument("--as-of", help="ISO timestamp with timezone")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--destination", type=Path, help="new absolute directory for build only"
    )
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--json", action="store_true", help="compact JSON")
    formats.add_argument(
        "--html",
        action="store_true",
        help="private report on stdout for analyze or forecast",
    )
    args = parser.parse_args(argv)
    action = args.action
    if (
        action in per_company
        and not args.symbol
        or bool(args.metric) != (action == "lineage")
        or args.symbol
        and action
        not in (*per_company, "coverage", "quality", "freshness", "ratios", "analyze", "issues", "forecast")
        or args.html
        and action not in ("analyze", "forecast")
        or args.dry_run != (action == "refresh")
        or bool(args.destination) != (action == "build")
    ):
        parser.error(
            "check command arguments; refresh requires --dry-run and build requires --destination"
        )
    if args.as_of and action in ("sources", "build", "refresh"):
        parser.error("cutoff applies to financial inspection only")
    if action == "sources":
        with (
            Path(__file__)
            .with_name("source_policy.csv")
            .open(encoding="utf8") as stream
        ):
            result = list(csv.DictReader(stream))
    else:
        now = datetime.now(UTC)
        cutoff = stamp(args.as_of) if args.as_of else now
        if cutoff > now:
            parser.error("future cutoff")
        target = ":memory:"
        if args.destination:
            folder = args.destination
            if not folder.is_absolute() or any(
                p.is_symlink() or p.is_junction() for p in folder.parents
            ):
                parser.error(
                    "use a fresh absolute folder under a trusted private directory"
                )
            outside_project(folder)
            folder.mkdir(mode=0o700)
            target = str(folder / "financial.duckdb")
        with duckdb.connect(target) as db:
            ingest(db, SNAPSHOT.read_bytes())
            if (
                args.as_of
                and not db.execute(
                    "select count(*) from captures where captured <= ?", [cutoff]
                ).fetchone()[0]
            ):
                parser.error("no snapshot had been collected by that cutoff")
            report = inspect_capture(db, cutoff.isoformat())
            if args.symbol and args.symbol not in report["companies"]:
                parser.error("symbol absent from this snapshot")
            result = output(db, report, action, args.symbol, args.metric)
            if not args.as_of and action in (
                "status",
                "validate",
                "inventory",
                "company",
                "freshness",
                "build",
            ):
                sample = bond_sample()
                result["bonds"] = {
                    "as_of": sample["asOf"],
                    "status": fresh(sample["asOf"], now.date(), "bond"),
                    "scope": "fund sample and grouped notes; collection time unknown; no market yields",
                    "individual": sum(
                        len(c.get("bonds", [])) for c in sample["issuers"].values()
                    ),
                    "groups": sum(
                        len(c.get("groups", [])) for c in sample["issuers"].values()
                    ),
                }
                if action == "company":
                    result["bonds"]["sample"] = sample["issuers"].get(args.symbol)
                    result["bonds"]["sources"] = sample["sources"]
            if args.destination:
                result["database"] = target
    if args.html:
        from .performance_report import render

        print(render(result, forecast=action == "forecast"))
        return
    print(
        json.dumps(
            result, indent=None if args.json else 2, default=str, allow_nan=False
        )
    )
