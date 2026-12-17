"""Private Finnhub quote and daily candle collector; no public export."""
import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from filelock import FileLock

from .daily import _NoRedirect
from .ops.coverage import available
from .public_sources import ISSUERS


class FinnhubError(ValueError):
    pass


def number(value, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FinnhubError("Invalid numeric observation")
    if not math.isfinite(value) or (positive and value <= 0):
        raise FinnhubError("Invalid numeric observation")
    return value


def timestamp(value):
    if type(value) is not int or not 0 < value <= int(time.time()) + 60:
        raise FinnhubError("Invalid provider timestamp")
    return value


def quote_rows(payload):
    t = timestamp(payload.get("t"))
    c, o, h, low, pc = (
        number(payload.get(k), positive=True) for k in ("c", "o", "h", "l", "pc")
    )
    if not low <= min(o, c) <= max(o, c) <= h:
        raise FinnhubError("Invalid quote range")
    return [(t, o, h, low, c, None, pc)]


def candle_rows(payload):
    if payload.get("s") == "no_data":
        return []
    keys = ("t", "o", "h", "l", "c", "v")
    if payload.get("s") != "ok" or not all(
        isinstance(payload.get(k), list) for k in keys
    ):
        raise FinnhubError("Invalid candle response")
    sizes = {len(payload[k]) for k in keys}
    if len(sizes) != 1 or not next(iter(sizes)):
        raise FinnhubError("Mismatched candle arrays")
    rows = []
    seen = set()
    for t, o, h, low, c, v in zip(*(payload[k] for k in keys), strict=True):
        t = timestamp(t)
        o, h, low, c = (number(x, positive=True) for x in (o, h, low, c))
        v = number(v)
        if t in seen or not low <= min(o, c) <= max(o, c) <= h or v < 0:
            raise FinnhubError("Invalid candle range or duplicate timestamp")
        seen.add(t)
        rows.append((t, o, h, low, c, v, None))
    return sorted(rows)


class Client:
    def __init__(self, key, calls_per_minute=30):
        if not key or not 1 <= calls_per_minute <= 60:
            raise FinnhubError("Missing FINNHUB_API_KEY or invalid rate limit")
        self.key = key
        self.interval = 60 / calls_per_minute
        self.last = None
        self.opener = build_opener(_NoRedirect())

    def get(self, endpoint, params):
        if endpoint not in ("quote", "stock/candle"):
            raise FinnhubError("Endpoint not allowed")
        if self.last is not None:
            time.sleep(max(0, self.interval - (time.monotonic() - self.last)))
        self.last = time.monotonic()
        req = Request(
            "https://finnhub.io/api/v1/" + endpoint + "?" + urlencode(params),
            headers={"X-Finnhub-Token": self.key, "Accept": "application/json"},
        )
        try:
            with self.opener.open(req, timeout=30) as response:
                raw = response.read(8_000_001)
        except HTTPError as exc:
            raise FinnhubError(f"Finnhub HTTP {exc.code}; collection stopped") from None
        except (OSError, ValueError):
            raise FinnhubError("Finnhub connection failed") from None
        if len(raw) > 8_000_000:
            raise FinnhubError("Oversized response")
        try:
            payload = json.loads(raw)
        except ValueError:
            raise FinnhubError("Invalid JSON") from None
        if not isinstance(payload, dict) or "error" in payload:
            raise FinnhubError("Provider rejected request; check permissions and quota")
        return payload, hashlib.sha256(raw).hexdigest()


def collect(symbols, mode, client, database, days):
    if mode not in ("quote", "candle") or not 1 <= days <= 3650:
        raise FinnhubError("Invalid collection mode or lookback")
    reviewed = set(ISSUERS) | available()
    if not symbols or not set(symbols) <= reviewed or not all(
        re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", s) for s in symbols
    ):
        raise FinnhubError("Select verified covered symbols only")
    database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with FileLock(str(database) + ".lock", timeout=0), sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS finnhub_observation (
            symbol TEXT NOT NULL, kind TEXT NOT NULL, basis TEXT NOT NULL,
            observed_at INTEGER NOT NULL, open REAL, high REAL, low REAL,
            close REAL NOT NULL, volume REAL, previous_close REAL,
            source_sha256 TEXT NOT NULL, retrieved_at TEXT NOT NULL,
            PRIMARY KEY(symbol, kind, observed_at, source_sha256))""")
        for symbol in sorted(set(symbols)):
            params = {"symbol": symbol}
            if mode == "candle":
                end = datetime.now(UTC)
                params.update({"resolution": "D", "from": int(
                    (end - timedelta(days=days)).timestamp()), "to": int(end.timestamp())})
            payload, sha = client.get("quote" if mode == "quote" else "stock/candle", params)
            rows = quote_rows(payload) if mode == "quote" else candle_rows(payload)
            basis = "provider_quote" if mode == "quote" else "provider_split_adjusted_daily"
            stamp = datetime.now(UTC).isoformat()
            with db:
                db.executemany(
                    "INSERT OR IGNORE INTO finnhub_observation VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(symbol, mode, basis, *row, sha, stamp) for row in rows],
                )
            print(f"{symbol}: {len(rows)} observations", flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="Private Finnhub market-data capture")
    parser.add_argument("--mode", choices=["quote", "candle"], default="quote")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--symbols", nargs="+")
    group.add_argument("--all-covered", action="store_true")
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--calls-per-minute", type=int, default=30)
    parser.add_argument("--confirm-private-use", required=True, action="store_true")
    args = parser.parse_args()
    symbols = sorted(set(ISSUERS) | available()) if args.all_covered else args.symbols
    try:
        collect(symbols, args.mode, Client(os.getenv("FINNHUB_API_KEY"),
                args.calls_per_minute), Path(os.getenv("AEGIS_STATE", "data")) /
                "finnhub.sqlite", args.days)
    except (FinnhubError, OSError, sqlite3.Error) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
