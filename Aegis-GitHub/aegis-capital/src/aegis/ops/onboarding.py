"""Incremental private coverage built from authorized rosters and SEC captures."""

import gzip
import json
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from itertools import islice
from pathlib import Path
from urllib.error import HTTPError

from filelock import FileLock

from ..company import trailing
from ..public_data import ACCESSION
from ..public_sources import ISSUERS
from . import coverage, roster
from .evidence import SNAPSHOT
from .store import digest


def directory():
    root = coverage.directory() / "onboarding"
    if "docs" in {p.lower() for p in root.resolve().parts}:
        raise ValueError("Private storage required")
    return root


def private_index():
    path = directory() / "active.json"
    return (
        json.loads(path.read_bytes()) if path.exists() else {"as_of": "", "symbols": {}}
    )


def read_capture(folder, key, url, online):
    cached = (folder / f"{key}.ref").exists() and (folder / f"{key}.json.gz").exists()
    return coverage.read(folder, key, url, online and not cached)


class Session:
    """One serialized SEC stream for the batch, even across parallel normalizers."""

    def __init__(self, folder, online):
        self.folder = folder
        self.online = online
        self.lock = threading.Lock()
        self.stopped = False

    def read(self, key, url):
        with self.lock:
            if self.stopped:
                raise InterruptedError("SEC batch stopped")
            try:
                return read_capture(self.folder, key, url, self.online)
            except OSError as exc:
                if (
                    not isinstance(exc, (FileNotFoundError, gzip.BadGzipFile))
                    and getattr(exc, "code", None) != 404
                ):
                    self.stopped = True
                raise


def financials(session, symbol, cik, listing_ref):
    """Share SEC response bytes by CIK. Normalize each mapped listing separately."""
    refs = {"listing": listing_ref}
    values = []
    for key, url in coverage.urls(symbol, cik).items():
        value, refs[key] = session.read(cik + key[len(symbol) :], url)
        values.append(value)
    stamps = [datetime.fromisoformat(r["retrieved"]) for r in refs.values()]
    if any(not s.tzinfo or s > datetime.now(UTC) for s in stamps):
        raise ValueError("Invalid source time")
    cutoff = min(stamps)
    issuer = coverage.normalize(symbol, cik, *values, cutoff)
    return {"issuer": issuer, "sources": refs, "as_of": cutoff.isoformat()}


def load(symbol, entry):
    """Rebuild at the existing research boundary from checksum-verified inputs."""
    if not roster.TICKER.fullmatch(symbol):
        raise ValueError("Invalid ticker")
    folder = directory() / "captures" / entry["batch"]
    listing, meta = coverage.read(folder, "listing", coverage.LISTING)
    cik = coverage.mapping(symbol, listing)
    record = financials(Session(folder, False), symbol, cik, meta)
    if digest(record) != entry["digest"]:
        raise ValueError("Onboarding evidence changed")
    return record["issuer"], record["sources"], record["as_of"]


def check(issuer):
    """Reconcile cached and previously published records before indexing them."""
    if issuer["ttm"] != trailing(issuer["quarterly"], issuer.get("lag", False)):
        raise ValueError("Trailing totals mismatch")
    for kind, minimum in (("annual", 5), ("quarterly", 12)):
        periods = issuer[kind]
        dates = [r["end"] for r in periods]
        if len(dates) < minimum or dates != sorted(set(dates)):
            raise ValueError("Incomplete or duplicate periods")
        for r in periods:
            if not ACCESSION.fullmatch(r["id"]) or r["end"] > r["filed"]:
                raise ValueError("Invalid filing period")
            if (
                r["sales"] <= 0
                or abs(r["profitMargin"] - 100 * r["profit"] / r["sales"]) > 0.00001
            ):
                raise ValueError("Profit margin discrepancy")
            if "fcf" in r and r["fcf"] != r["ocf"] - r["capex"]:
                raise ValueError("Cash flow discrepancy")
            if "liabilities" in r:
                total = r.get("totalEquity", r.get("equity"))
                other = sum(
                    r.get(k, 0)
                    for k in ("redeemable", "temporaryParent", "temporaryTotal")
                )
                if abs(r["assets"] - r["liabilities"] - total - other) > 1_000_000:
                    raise ValueError("Balance mismatch")
            elif r["assets"] != r["balanceTotal"]:
                raise ValueError("Missing balance check")


def details(record, public=False):
    issuer = record["issuer"]
    check(issuer)
    return {
        "cik": issuer["cik"],
        "annual": [r["end"] for r in issuer["annual"]],
        "quarterly": [r["end"] for r in issuer["quarterly"]],
        "last_success": record["as_of"],
        "status": "validated",
        "public_eligible": public,
        "source": "existing public snapshot" if public else "private SEC capture",
        "ttm": bool(issuer["ttm"]),
        "latest_cash_flow": "fcf" in issuer["quarterly"][-1],
        "quarterly_continuity": all(
            80
            <= (date.fromisoformat(b["end"]) - date.fromisoformat(a["end"])).days
            <= 119
            for a, b in zip(issuer["quarterly"], issuer["quarterly"][1:])
        ),
        "cover_shares": bool(issuer.get("coverShares")),
        "sec_industry": issuer.get("profile", {}).get("industry")
        if public
        else issuer["sector"],
        "evidence": digest(record),
    }


def capture(session, meta, symbol, cik):
    folder = session.folder
    checkpoint = folder / (symbol + ".checkpoint.json")
    if checkpoint.exists():
        saved = json.loads(checkpoint.read_bytes())
        record = saved["record"]
        if (
            digest(record) != saved["digest"]
            or record["sources"]["listing"] != meta
            or record["issuer"]["cik"] != cik
            or record["issuer"]["symbol"] != symbol
        ):
            raise ValueError("Checkpoint integrity failure")
        for key, url in coverage.urls(symbol, cik).items():
            _, ref = coverage.read(
                folder, cik + key[len(symbol) :], url, verify_only=True
            )
            if ref != record["sources"][key]:
                raise ValueError("Source changed")
    else:
        record = financials(session, symbol, cik, meta)
        result = details(record)
        roster.write(checkpoint, {"record": record, "digest": result["evidence"]})
        return result
    return details(record)


def capture_date(root, key, online):
    marker = root / "progress" / f"{key}.json"
    today = datetime.now(UTC).date()
    if marker.exists():
        state = json.loads(marker.read_bytes())
        started = date.fromisoformat(state["batch"])
        # Allow a run crossing UTC midnight to finish against the same listing.
        if not state.get("complete") and 0 <= (today - started).days <= 1:
            return started.isoformat()
        if (
            not online
            and (root / "captures" / started.isoformat() / "listing.ref").exists()
        ):
            return started.isoformat()
    batches = sorted(p.parent.name for p in (root / "captures").glob("*/listing.ref"))
    return today.isoformat() if online or not batches else batches[-1]


def refresh_sec(root, rows, online, workers, batch):
    """Only SEC retrieval is serialized. Limit both queued jobs and resident filings."""
    captures = root / "captures"
    folder = captures / batch
    public = json.loads(SNAPSHOT.read_bytes())
    published = {r["symbol"]: r for r in public["issuers"]}
    listing = meta = None
    if not any(r["status"] == "pending" for r in rows):
        return {}
    if online:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if online or (folder / "listing.ref").exists():
        listing, meta = read_capture(folder, "listing", coverage.LISTING, online)
    assignments = defaultdict(list)
    identities = root / "identities.json"
    known = json.loads(identities.read_bytes()) if identities.exists() else {}
    issuer_ciks = defaultdict(set)
    for issuer, cik in known.values():
        issuer_ciks[issuer].add(cik)
    for row in rows:
        if row["status"] != "pending":
            continue
        symbol = row["ticker"]
        try:
            if listing is not None:
                cik = coverage.mapping(symbol, listing)
            elif symbol in ISSUERS:
                cik = ISSUERS[symbol][0]
            else:
                raise FileNotFoundError
            if (row["cik"] and row["cik"] != cik) or (
                symbol in ISSUERS and ISSUERS[symbol][0] != cik
            ):
                raise ValueError("CIK mismatch")
            if known.get(row["security"], [row["issuer"], cik]) != [row["issuer"], cik]:
                raise ValueError("Stable security reassigned")
            row["cik"] = cik
            issuer_ciks[row["issuer"]].add(cik)
            assignments[symbol].append(row)
        except FileNotFoundError:
            row.update(status="excluded", reason="SEC capture unavailable offline")
        except ValueError as exc:
            roster.exclude(row, str(exc))

    session = Session(folder, online)

    def process(item):
        symbol, group = item
        cik = group[0]["cik"]
        try:
            if len(issuer_ciks[group[0]["issuer"]]) > 1:
                raise ValueError("Issuer maps to multiple CIKs")
            if (
                not online
                and symbol in published
                and not (folder / (symbol + ".checkpoint.json")).exists()
            ):
                issuer = published[symbol]
                if issuer["cik"] != cik:
                    raise ValueError("Public mapping mismatch")
                return details({"issuer": issuer, "as_of": public["asOf"]}, True)
            return capture(session, meta, symbol, cik)
        except FileNotFoundError:
            return {"status": "excluded", "reason": "SEC capture unavailable offline"}
        except HTTPError as exc:
            if exc.code == 404:
                return {"status": "excluded", "reason": "SEC resource missing"}
            raise
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            ArithmeticError,
            EOFError,
            gzip.BadGzipFile,
        ) as exc:
            return {
                "status": "quarantined",
                "reason": str(exc)[:180] or type(exc).__name__,
            }

    active = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = iter(assignments.items())
        while chunk := list(islice(pending, workers)):
            for (symbol, group), result in zip(
                chunk, pool.map(process, chunk), strict=True
            ):
                for row in group:
                    row.update(result)
                    if row["status"] != "validated":
                        continue
                    known[row["security"]] = [row["issuer"], row["cik"]]
                    row["industry"] = row["industry"] or result["sec_industry"]
                    if symbol not in ISSUERS:
                        active[symbol] = {"batch": batch, "digest": result["evidence"]}
    roster.write(identities, known)
    return active


def refresh(root, key, data, args):
    rows = data["payload"]["rows"]
    marker = root / "progress" / f"{key}.json"
    batch = capture_date(root, key, args.online)
    if args.online:
        roster.write(marker, {"batch": batch})
    active = refresh_sec(root, rows, args.online, args.workers, batch)
    market_data(root, rows, args)
    registry = root / "registries" / f"{key}.json"
    if registry.exists():
        prior = json.loads(registry.read_bytes())
        for row, old in zip(rows, prior["rows"], strict=True):
            if not row["last_success"]:
                row["last_success"] = old["last_success"]
            if (
                not args.market
                and "authorized_daily" in old["market"]
                and row["status"] in ("validated", "inactive")
            ):
                row["market"]["authorized_daily"] = old["market"]["authorized_daily"]
    for row in rows:
        if row["status"] == "validated":
            row["missing"] = [
                field
                for field in (
                    "sector",
                    "industry",
                    "ttm",
                    "cover_shares",
                    "latest_cash_flow",
                    "quarterly_continuity",
                    "market",
                )
                if not row[field]
            ]
    as_of = data["payload"]["as_of"]
    result = {
        "snapshot": key,
        "as_of": as_of,
        "received": data["received"],
        "rows": rows,
        "report": roster.summary(rows),
    }
    roster.write(registry, result)
    roster.write(
        root / "quarantine" / f"{key}.json",
        [r for r in rows if r["status"] == "quarantined"],
    )
    if as_of >= private_index()["as_of"]:
        roster.write(
            root / "active.json",
            {
                "as_of": as_of,
                "snapshot": key,
                "symbols": active,
                "blocked": sorted(
                    {
                        r["ticker"]
                        for r in rows
                        if r["status"] in ("excluded", "quarantined")
                    }
                ),
            },
        )
    if args.online:
        roster.write(marker, {"batch": batch, "complete": True})
    return result["report"]


def market_data(root, rows, args):
    """Join licensed files by security. Never join quote data on ticker alone."""
    import duckdb
    import httpx

    from .. import finnhub
    from ..providers import load_local

    if args.market:
        frame = load_local(args.market, "Market", authorized=args.authorized)
        if (frame.available_at < frame.session).any() or (
            frame.available_at > finnhub.now()
        ).any():
            raise ValueError("Invalid market availability")
        by_security = {}
        for security, group in frame.groupby("security"):
            by_security[str(security)] = {
                "first": str(group.session.min().date()),
                "last": str(group.session.max().date()),
                "sessions": group.session.nunique(),
            }
        for row in rows:
            if (
                row["status"] in ("validated", "inactive")
                and row["security"] in by_security
            ):
                row["market"]["authorized_daily"] = by_security[row["security"]]

    valid = {r["ticker"]: (r["cik"],) for r in rows if r["status"] == "validated"}
    base = root.parent.parent
    catalog = base / "catalog.duckdb"
    if not valid or not (catalog.exists() or args.quotes):
        return
    if any(
        p.is_symlink()
        for p in (catalog, base / "silver", base / "bronze", base / "quarantine")
    ):
        raise ValueError("Private warehouse required")
    with (
        FileLock(base / "writer.lock", timeout=10),
        duckdb.connect(str(catalog), read_only=not args.quotes) as db,
        httpx.Client(timeout=15, trust_env=False) as client,
    ):
        if args.quotes:
            feed = finnhub.Finnhub(client, issuers=valid)
            for ticker in sorted(valid):
                try:
                    finnhub.refresh(
                        db, base, feed, "quote", ticker, None, False, quiet=True
                    )
                except finnhub.FeedError as exc:
                    for row in rows:
                        if row["status"] == "validated" and row["ticker"] >= ticker:
                            row["market_error"] = "Quote batch stopped: " + str(exc)
                    break
                except finnhub.PriceError as exc:
                    for row in rows:
                        if row["ticker"] == ticker:
                            row["market_error"] = str(exc)
        tables = {r[0] for r in db.execute("show tables").fetchall()}
        for table, field in (
            ("finnhub_daily", "session"),
            ("finnhub_quote", "source_at"),
        ):
            if table not in tables:
                continue
            result = db.execute(
                f"select security,cik,count(*),max({field}) from {table} group by security,cik"
            ).fetchall()
            observed = {
                (ticker, cik): {"count": n, "last": last.isoformat()}
                for ticker, cik, n, last in result
            }
            for row in rows:
                identity = (row["ticker"], row["cik"])
                if row["status"] == "validated" and identity in observed:
                    row["market"][table] = observed[identity]


def configure(parser):

    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--roster", type=Path, help="Legacy single-symbol CSV")
    modes.add_argument(
        "--import-roster", type=Path, help="Authorized dated Membership CSV"
    )
    modes.add_argument("--refresh", metavar="SNAPSHOT")
    modes.add_argument("--report", metavar="SNAPSHOT")
    parser.add_argument("--as-of", type=date.fromisoformat)
    parser.add_argument(
        "--authorized",
        action="store_true",
        help="Confirm private input and retention rights",
    )
    parser.add_argument("--online", action="store_true", help="Allow SEC retrieval")
    parser.add_argument(
        "--quotes", action="store_true", help="Also fetch authorized Finnhub quotes"
    )
    parser.add_argument("--market", type=Path, help="Authorized Market CSV or Parquet")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument("--dry-run", action="store_true")


def execute(args):
    if args.quotes and not (args.online and args.authorized and args.refresh):
        raise PermissionError("Quotes require --refresh, --online and --authorized")
    if args.market and not (args.authorized and args.refresh):
        raise PermissionError("Market file requires --refresh and --authorized")
    if bool(args.as_of) != bool(args.import_roster):
        raise ValueError("--as-of and --import-roster must be used together")
    if not (args.import_roster or args.refresh or args.report):
        if args.dry_run:
            return {
                "legacy_candidates": [
                    s for s in coverage.symbols(args.roster) if s not in ISSUERS
                ],
                "online": args.online,
            }
        return coverage.build(args.roster, args.online)
    root = directory()
    if args.import_roster:
        payload = roster.membership(args.import_roster, args.as_of, args.authorized)
        key = digest(payload)
        result = {"snapshot": key, **roster.summary(payload["rows"])}
        if not args.dry_run:
            root.mkdir(parents=True, exist_ok=True, mode=0o700)
            with FileLock(root.parent / ".lock", timeout=10):
                path = root / "rosters" / f"{key}.json"
                if not path.exists():
                    roster.write(
                        path,
                        {"payload": payload, "received": datetime.now(UTC).isoformat()},
                    )
                else:
                    roster.snapshot(root, key)
        return result
    key = args.refresh or args.report
    data = roster.snapshot(root, key)
    path = root / "registries" / f"{key}.json"
    if args.report:
        return {
            "snapshot": key,
            "registry": str(path) if path.exists() else None,
            **(
                json.loads(path.read_bytes())["report"]
                if path.exists()
                else roster.summary(data["payload"]["rows"])
            ),
        }
    if args.dry_run:
        symbols = sorted(
            {r["ticker"] for r in data["payload"]["rows"] if r["status"] == "pending"}
        )
        batch = capture_date(root, key, args.online)
        folder = root / "captures" / batch
        cached = [s for s in symbols if (folder / (s + ".checkpoint.json")).exists()]
        return {
            "snapshot": key,
            "workers": args.workers,
            "candidates": symbols,
            "capture_date": batch,
            "checkpoints": cached,
            "sec_download_candidates": [s for s in symbols if s not in cached]
            if args.online
            else [],
            "quotes_if_validated": args.quotes,
            "market_file": bool(args.market),
            **roster.summary(data["payload"]["rows"]),
        }
    with FileLock(root.parent / ".lock", timeout=10):
        return {
            "snapshot": key,
            "registry": str(path),
            **refresh(root, key, data, args),
        }
