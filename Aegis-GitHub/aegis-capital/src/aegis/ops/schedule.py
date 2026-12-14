"""Idempotent UTC schedules and accession-based SEC change detection."""

import json
from datetime import UTC, datetime

from ..public_data import ACCESSION
from ..public_sources import ISSUERS, request
from .evidence import packet


def periodic(now):
    if now.tzinfo is None:
        raise ValueError("UTC required")
    now = now.astimezone(UTC)
    if now.hour >= 22 and now.weekday() < 5:
        yield "daily", str(now.date())
    if now.weekday() == 5 and now.hour >= 12:
        yield "weekly", now.strftime("%G-W%V")
    if now.month in (1, 4, 7, 10) and now.day == 1 and now.hour >= 12:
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
                )
            )
    with db.transaction() as con:
        con.execute(
            "INSERT OR REPLACE INTO markers VALUES(?,?)",
            (key, json.dumps(sorted(known | items.keys()))),
        )
    return queued


def tick(db, cfg, symbols, now, watch=False):
    queued = []
    for symbol in symbols:
        p = packet(symbol)
        for kind, period in periodic(now):
            queued.append(
                db.submit(
                    p,
                    kind,
                    cfg.provider,
                    cfg.model,
                    cfg.run_limit,
                    f"{symbol}:{period}:{kind}",
                )
            )
        if watch:
            raw = json.loads(request(p["sources"][symbol + "-sub"]["url"]))
            queued.extend(changed(db, cfg, p, filings(symbol, raw, now, cik=p["cik"])))
    return queued
