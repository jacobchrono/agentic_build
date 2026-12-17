"""Snapshot and private coverage inventory. Never treat demo prices as market data."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

from ..public_sources import ISSUERS
from .evidence import SNAPSHOT
from .onboarding import details


def cached_prices(root):
    import duckdb

    path = root / "catalog.duckdb"
    prices = {}
    if not path.exists():
        return prices
    if path.is_symlink():
        raise ValueError("Linked warehouse")
    with duckdb.connect(
        str(path), read_only=True, config={"enable_external_access": "false"}
    ) as db:
        tables = {r[0] for r in db.execute("show tables").fetchall()}
        for table in ("finnhub_daily", "finnhub_quote"):
            if table not in tables:
                continue
            for symbol, cik, n, first, last, received in db.execute(
                f"select security,cik,count(*),min(source_at),max(source_at),max(retrieved_at) from {table} group by security,cik"
            ).fetchall():
                if symbol in ISSUERS and ISSUERS[symbol][0] == cik:
                    prices.setdefault(symbol, {})[table] = {
                        "observations": n,
                        "first": str(first),
                        "last": str(last),
                        "retrieved": str(received),
                    }
    return prices


def coverage(root: Path):
    raw = json.loads(SNAPSHOT.read_bytes())
    bonds = json.loads(SNAPSHOT.with_name("bonds.json").read_bytes())
    today = datetime.now(UTC).date()

    def stale(day, limit):
        return not 0 <= (today - date.fromisoformat(day[:10])).days <= limit

    prices = cached_prices(root)
    items = []
    symbols = [c["symbol"] for c in raw["issuers"]]
    if (
        len(symbols) != len(ISSUERS)
        or set(symbols) != set(ISSUERS)
        or set(bonds["issuers"]) != set(symbols)
    ):
        raise ValueError("Unexpected dashboard coverage")
    for c in raw["issuers"]:
        symbol = c["symbol"]
        if ISSUERS[symbol][0] != c["cik"]:
            raise ValueError("CIK mismatch")
        row = details({"as_of": raw["asOf"], "issuer": c}, public=True)
        missing = [
            key
            for key in (
                "ttm",
                "latest_cash_flow",
                "cover_shares",
                "quarterly_continuity",
            )
            if not row[key]
        ]
        if (c.get("ttm") or {}).get("salesGrowth") is None:
            missing.append("trailing_growth")
        if symbol not in prices:
            missing.append("market_prices")
        if stale(row["quarterly"][-1], 155):
            missing.append("quarter_stale_or_future")
        for kind, data in prices.get(symbol, {}).items():
            if stale(data["last"], 4):
                missing.append(kind + "_stale_or_future")
        items.append(
            {
                **row,
                "symbol": symbol,
                "company": c["name"],
                "market": prices.get(symbol, {}),
                "missing_or_flagged": missing,
                "reconciliation": "passed",
                "last_filed": c["quarterly"][-1]["filed"],
                "source_dates": {
                    key: raw["sources"][symbol + "-" + key]["retrieved"]
                    for key in ("facts", "sub")
                },
            }
        )
    registries = []
    folder = root / "expanded" / "onboarding" / "registries"
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unsafe coverage path")
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink():
            raise ValueError("Linked registry")
        record = json.loads(path.read_bytes())
        registries.append({k: record[k] for k in ("snapshot", "as_of", "report")})
    return {
        "as_of": raw["asOf"],
        "checked": today.isoformat(),
        "snapshot_stale_or_future": stale(raw["asOf"], 7),
        "treasury": {
            "first": raw["rates"][0][0],
            "last": raw["rates"][-1][0],
            "count": len(raw["rates"]),
            "stale_or_future": stale(raw["rates"][-1][0], 7),
        },
        "bond_sample": bonds["asOf"],
        "bond_capture_time": "Unavailable. Source hashes recorded in bonds.json.",
        "treasury_retrieval": {
            k: v["retrieved"] for k, v in raw["sources"].items() if k.isdigit()
        },
        "warehouse_quarantine_count": sum(
            p.is_file() for p in (root / "quarantine").glob("*")
        )
        if not (root / "quarantine").is_symlink()
        else None,
        "issuer_count": len(items),
        "annual_records": sum(len(r["annual"]) for r in items),
        "quarters": sum(len(r["quarterly"]) for r in items),
        "with_market_prices": len(prices),
        "benchmarks": "No verified index benchmark bundled. Authorized external files must be supplied explicitly.",
        "rights": "SEC and Treasury snapshot. Licensed inputs require permission for use, retention and backup. No redistribution.",
        "registries": registries,
        "scope": "Selected issuers only. Unverified membership. No inferred index coverage.",
        "issuers": items,
    }
