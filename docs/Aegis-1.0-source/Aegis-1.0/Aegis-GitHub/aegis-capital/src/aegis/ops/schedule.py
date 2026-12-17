"""Idempotent UTC schedules and accession-based SEC change detection."""

import json
import os
import re
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from filelock import FileLock

from ..public_data import ACCESSION
from ..public_sources import ISSUERS, request
from .evidence import packet
from .store import Suspended


@dataclass(frozen=True)
class Schedule:
    daily_at: str = "22:00"
    weekly_at: str = "12:00"
    weekday: int = 5
    quarterly_at: str = "12:00"
    quarter_day: int = 1
    market_at: str = "off"
    interval: int = 900
    watch_sec: bool = False

    def __post_init__(self):
        for clock in (self.daily_at, self.weekly_at, self.quarterly_at, self.market_at):
            if not re.fullmatch(r"off|(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
                raise ValueError("Use HH:MM UTC or off")
        if not (
            0 <= self.weekday <= 6
            and 1 <= self.quarter_day <= 28
            and 60 <= self.interval <= 86400
        ):
            raise ValueError("Invalid schedule")

    @property
    def research(self):
        return self.watch_sec or any(
            v != "off" for v in (self.daily_at, self.weekly_at, self.quarterly_at)
        )


def periodic(now, plan=Schedule()):
    if now.tzinfo is None:
        raise ValueError("UTC required")
    now = now.astimezone(UTC)
    clock = now.strftime("%H:%M")
    if plan.daily_at != "off" and clock >= plan.daily_at and now.weekday() < 5:
        yield "daily", str(now.date())
    if (
        plan.weekly_at != "off"
        and now.weekday() == plan.weekday
        and clock >= plan.weekly_at
    ):
        yield "weekly", now.strftime("%G-W%V")
    if (
        plan.quarterly_at != "off"
        and now.month in (1, 4, 7, 10)
        and now.day == plan.quarter_day
        and clock >= plan.quarterly_at
    ):
        yield "quarterly", now.strftime("%Y-%m")


def filings(symbol, raw, now, *, cik=None):
    if raw["cik"] != (cik or ISSUERS[symbol][0]) or symbol not in raw["tickers"]:
        raise ValueError("SEC identity mismatch")
    recent = raw["filings"]["recent"]
    result = {}
    for i, form in enumerate(recent["form"]):
        if form not in {"10-K", "10-Q", "8-K", "10-K/A", "10-Q/A", "8-K/A"}:
            continue
        acc = recent["accessionNumber"][i]
        stamp = datetime.fromisoformat(recent["acceptanceDateTime"][i])
        if not ACCESSION.fullmatch(acc) or stamp.tzinfo is None:
            raise ValueError("Unverified filing")
        if stamp <= now:
            result[acc] = {
                "accession": acc,
                "form": form,
                "accepted": stamp.astimezone(UTC).isoformat(),
            }
    return result


def changed(db, cfg, p, items):
    """First successful poll establishes a baseline. Update only after durable enqueue."""
    if not items:
        raise ValueError("No filings")
    key = "SEC:" + p["symbol"]
    with db.transaction(False) as con:
        row = con.execute("SELECT value FROM markers WHERE name=?", (key,)).fetchone()
    known = set(json.loads(row[0])) if row else set()
    queued = []
    if row:
        for accession in sorted(items.keys() - known):
            trigger = items[accession]
            queued.append(
                db.submit(
                    {**p, "trigger": trigger},
                    "filing",
                    cfg.provider,
                    cfg.model,
                    cfg.run_limit,
                    f"{key}:{accession}",
                    execution=cfg.execution(),
                    scheduled=True,
                )
            )
    with db.transaction() as con:
        con.execute(
            "INSERT OR REPLACE INTO markers VALUES(?,?)",
            (key, json.dumps(sorted(known | items.keys()))),
        )
    return queued


def tick(db, cfg, symbols, now, watch=False, plan=Schedule()):
    queued = []
    for symbol in symbols:
        if db.paused("schedules") or db.paused("assignments"):
            break
        due = list(periodic(now, plan))
        if not due and not watch:
            continue
        p = packet(symbol)
        for kind, period in due:
            queued.append(
                db.submit(
                    p,
                    kind,
                    cfg.provider,
                    cfg.model,
                    cfg.run_limit,
                    f"{symbol}:{period}:{kind}",
                    execution=cfg.execution(),
                    scheduled=True,
                )
            )
        if watch and not db.paused("schedules") and not db.paused("assignments"):
            raw = json.loads(request(p["sources"][symbol + "-sub"]["url"]))
            queued.extend(changed(db, cfg, p, filings(symbol, raw, now, cik=p["cik"])))
    return queued


def quote(db, symbol, feed, now):
    """Run the existing private writer. A successful check may reuse a cached quote."""
    import duckdb

    from ..finnhub import refresh

    key = "quote:" + symbol
    with db.transaction(False) as con:
        row = con.execute("SELECT value FROM markers WHERE name=?", (key,)).fetchone()
    root = db.path.parent
    catalog = root / "catalog.duckdb"
    if row and catalog.is_file() and json.loads(row[0])["date"] == str(now.date()):
        return
    if any(
        p.is_symlink()
        for p in (
            root,
            catalog,
            root / "writer.lock",
            root / "bronze",
            root / "silver",
            root / "quarantine",
        )
    ):
        raise ValueError("Private warehouse required")
    with (
        FileLock(str(root / "writer.lock"), timeout=10),
        duckdb.connect(str(catalog)) as warehouse,
    ):
        if db.paused("schedules"):
            return
        refresh(warehouse, root, feed, "quote", symbol, None, False, quiet=True)
        source = warehouse.execute(
            "SELECT max(source_at) FROM finnhub_quote WHERE security=? AND cik=?",
            [symbol, ISSUERS[symbol][0]],
        ).fetchone()[0]
        if source is None:
            raise ValueError("Missing quote")
        db.marker(key, {"date": str(now.date()), "source_at": source.timestamp()})


def poll(db, cfg, symbols, plan, stop, *, once=False, authorize_quotes=False):
    """One scheduler per state directory. An interrupted poll can safely run again."""
    import httpx

    from ..finnhub import Finnhub

    if plan.market_at != "off" and (
        not authorize_quotes
        or not os.getenv("FINNHUB_API_KEY", "").strip()
        or set(symbols) - ISSUERS.keys()
    ):
        raise PermissionError(
            "Quote authorization, known symbols and credential required"
        )
    lock = db.path.parent / "schedule.lock"
    if lock.is_symlink():
        raise ValueError("Private lock required")
    config = {**asdict(plan), "symbols": symbols, "execution": cfg.execution()}

    def heartbeat(state):
        db.marker(
            "scheduler",
            {
                "state": state,
                "at": time.time(),
                "config": config,
                "errors": errors,
            },
        )

    def attempt(symbol, action, operation, *args):
        try:
            operation(*args)
        except Suspended:
            pass
        except Exception as exc:  # noqa: BLE001 - isolate each symbol, never log response text
            errors.append(
                {
                    "symbol": symbol,
                    "action": action,
                    "error": type(exc).__name__,
                }
            )

    with (
        FileLock(str(lock), timeout=0),
        httpx.Client(timeout=15, trust_env=False) as client,
    ):
        feed = Finnhub(client)
        while True:
            now = datetime.now(UTC)
            errors = []

            for symbol in symbols:
                if stop.is_set() or db.paused("schedules"):
                    break
                heartbeat("polling")
                if (
                    plan.market_at != "off"
                    and now.weekday() < 5
                    and now.strftime("%H:%M") >= plan.market_at
                ):
                    attempt(symbol, "quote", quote, db, symbol, feed, now)
                if plan.research and not stop.is_set():
                    attempt(
                        symbol,
                        "research",
                        tick,
                        db,
                        cfg,
                        [symbol],
                        now,
                        plan.watch_sec,
                        plan,
                    )
            heartbeat(
                "paused" if db.paused("schedules") else "once" if once else "waiting"
            )
            if stop.is_set():
                heartbeat("stopped")
                return errors
            if once:
                return errors
            if stop.wait(plan.interval):
                heartbeat("stopped")
                return errors
