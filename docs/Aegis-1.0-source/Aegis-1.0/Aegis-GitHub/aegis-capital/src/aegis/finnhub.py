"""Opt-in Finnhub ingestion for the private market warehouse."""

import argparse
import json
import math
import os
import time
from datetime import date
from pathlib import Path

import duckdb
import exchange_calendars as xc
import httpx
import pandas as pd
from filelock import FileLock, Timeout

from .daily import PriceError, _unique
from .network import require_network
from .public_sources import ISSUERS
from .warehouse import load_finnhub

ENDPOINTS = {
    "quote": "/quote",
    "profile": "/stock/profile2",
    "metrics": "/stock/metric",
    "daily": "/stock/candle",
}
TTL = {
    "quote": pd.Timedelta(minutes=5),
    "profile": pd.Timedelta(days=1),
    "metrics": pd.Timedelta(days=1),
}
MAX_BYTES = 2_000_000
NY = "America/New_York"


def now():
    return pd.Timestamp.now(tz="UTC")


class FeedError(RuntimeError):
    """Only fixed, credential-free messages may cross the transport boundary."""


class Finnhub:
    def __init__(self, client: httpx.Client, *, issuers=ISSUERS):
        self.issuers = issuers
        self.client = client
        self.next_call = 0.0

    def fetch(self, kind, symbol, params, *, candles_authorized=False):
        if symbol not in self.issuers:
            raise FeedError("unknown ticker")
        if kind == "daily" and not candles_authorized:
            raise FeedError("daily candles require authorization")
        try:
            require_network()
        except PermissionError:
            raise FeedError("External requests disabled") from None
        key = os.environ.get("FINNHUB_API_KEY", "").strip()
        if not key or not key.isascii() or not key.isprintable():
            raise FeedError("missing or invalid FINNHUB_API_KEY")
        url = "https://finnhub.io/api/v1" + ENDPOINTS[kind]
        for attempt in range(2):
            delay = self.next_call - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self.next_call = time.monotonic() + 1.1
            retry = 2
            try:
                with self.client.stream(
                    "GET",
                    url,
                    params={"symbol": symbol, **params},
                    headers={"X-Finnhub-Token": key},
                    follow_redirects=False,
                ) as response:
                    status = response.status_code
                    if status == 200:
                        body = bytearray()
                        for chunk in response.iter_bytes():
                            body.extend(chunk)
                            if len(body) > MAX_BYTES:
                                raise FeedError("oversized response")
                        data = json.loads(body, object_pairs_hook=_unique)
                        if (
                            not isinstance(data, dict)
                            or "error" in data
                            or key in json.dumps(data)
                        ):
                            raise FeedError(
                                "provider rejected request or unsafe response"
                            )
                        return data
                    if status == 401:
                        raise FeedError("authentication failed")
                    if status == 403:
                        raise FeedError("access denied by plan or credentials")
                    if status != 429 and not 500 <= status < 600:
                        raise FeedError("request rejected")
                    reason = "rate limited" if status == 429 else "provider unavailable"
                    wait = response.headers.get("Retry-After", "2")
                    if not wait.isdecimal() or len(wait) > 2 or int(wait) > 30:
                        raise FeedError(reason)
                    retry = max(retry, int(wait))
            except httpx.HTTPError:
                reason = "transport failure"
            except (ValueError, RecursionError):
                raise FeedError("invalid or duplicate response fields") from None
            if attempt:
                raise FeedError(reason)
            time.sleep(retry)


def finalized(market, stamp):
    """Use the same exchange and one-hour finalization margin as forecast()."""
    day = stamp.tz_convert(NY).tz_localize(None).normalize()
    last = market.date_to_session(day, direction="previous")
    if stamp < market.session_close(last) + pd.Timedelta(hours=1):
        last = market.previous_session(last)
    return last


def number(value):
    if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
        raise PriceError("missing or invalid price or metric")
    return float(value)


def timestamp(value):
    if type(value) is not int or value <= 0:
        raise PriceError("missing source timestamp")
    return pd.Timestamp(value, unit="s", tz="UTC")


def normalize(kind, symbol, data, retrieved, sessions=None, *, issuers=ISSUERS):
    """Allowlist fields. Never guess a source date for an undated snapshot."""
    if not data or data.get("s") == "no_data":
        raise PriceError("missing observations")
    if symbol not in issuers or any(
        data.get(k, symbol) != symbol for k in ("ticker", "symbol")
    ):
        raise PriceError("ticker mismatch")
    if kind == "daily":
        if data.get("s") != "ok" or not all(
            isinstance(data.get(k), list) for k in "tohlcv"
        ):
            raise PriceError("missing daily observations")
        dates = [timestamp(t) for t in data["t"]]
        days = pd.DatetimeIndex(dates).tz_localize(None).normalize()
        if days.has_duplicates:
            raise PriceError("duplicate session")
        if len(days) and days.max() < sessions[-1]:
            raise PriceError("stale daily results")
        if not days.equals(sessions) or any(len(data[k]) != len(days) for k in "ohlcv"):
            raise PriceError("missing or unexpected sessions")
        frame = pd.DataFrame(
            {
                "session": days.tz_localize("UTC"),
                "source_at": dates,
                **{
                    col: [number(v) for v in data[k]]
                    for k, col in zip(
                        "ohlcv", ["open", "high", "low", "close", "volume"]
                    )
                },
            }
        )
        # Finnhub's D bars are split-adjusted, with no dividend reinvestment.
        frame["adjusted"] = frame.close
        frame["basis"] = "split_adjusted"
        if (frame.volume % 1 != 0).any():
            raise PriceError("invalid volume")
    elif kind == "quote":
        stamp = timestamp(data.get("t"))
        market = xc.get_calendar("XNYS")
        day = finalized(market, retrieved)
        # A weekend can age a valid close. During trading require a recent tick.
        if stamp > retrieved or stamp < market.session_close(day) - pd.Timedelta(
            hours=1
        ):
            raise PriceError("stale or future quote")
        if market.is_open_on_minute(
            retrieved.floor("min")
        ) and retrieved - stamp > pd.Timedelta(hours=1):
            raise PriceError("stale quote")
        price = number(data.get("c"))
        low, high, opening = (number(data.get(k)) for k in ("l", "h", "o"))
        if not low <= min(opening, price) <= max(opening, price) <= high:
            raise PriceError("invalid quote range")
        frame = pd.DataFrame(
            [
                {
                    "source_at": stamp,
                    "price": price,
                    "open": opening,
                    "low": low,
                    "high": high,
                    "previous_close": number(data.get("pc")),
                }
            ]
        )
    elif kind == "profile":
        if data.get("ticker") != symbol or data.get("currency") != "USD":
            raise PriceError("ticker or currency mismatch")
        if not all(
            isinstance(data.get(k), str) and data[k].strip()
            for k in ("name", "exchange")
        ):
            raise PriceError("missing company profile")
        frame = pd.DataFrame(
            [
                {
                    "name": data["name"],
                    "exchange": data["exchange"],
                    "market_cap_millions": number(data.get("marketCapitalization")),
                    "shares_millions": number(data.get("shareOutstanding")),
                }
            ]
        )
    else:
        metrics = data.get("metric")
        if data.get("symbol") != symbol or not isinstance(metrics, dict):
            raise PriceError("missing metrics or ticker mismatch")
        low, high = (number(metrics.get(k)) for k in ("52WeekLow", "52WeekHigh"))
        if low > high:
            raise PriceError("invalid annual range")
        frame = pd.DataFrame([{"low_52w": low, "high_52w": high}])
    if "source_at" not in frame:
        frame["source_at"] = pd.Series([pd.NaT], dtype="datetime64[us, UTC]")
    return frame.assign(
        security=symbol,
        cik=issuers[symbol][0],
        provider="Finnhub",
        endpoint=ENDPOINTS[kind],
        currency="USD",
        retrieved_at=retrieved,
        available_at=retrieved,
        quality="source_time_unknown"
        if kind in ("profile", "metrics")
        else "validated",
    )


def missing_windows(db, symbol, since, stamp):
    """Request only missing exchange sessions, including gaps in earlier batches."""
    market = xc.get_calendar("XNYS")
    last = finalized(market, stamp)
    if since and since > last.date():
        raise PriceError("start after latest finalized session")
    stored = pd.DatetimeIndex([])
    if db is not None and "finnhub_daily" in db.execute("show tables").df().name.values:
        rows = db.execute(
            "select session from finnhub_daily where security=? order by session",
            [symbol],
        ).fetchall()
        if rows:
            stored = (
                pd.DatetimeIndex([r[0] for r in rows])
                .tz_convert("UTC")
                .tz_localize(None)
            )
    start = (
        pd.Timestamp(since)
        if since
        else (stored[0] if len(stored) else last - pd.Timedelta(days=30))
    )
    expected = market.sessions_in_range(start, last)
    missing = ~expected.isin(stored)
    i = 0
    while i < len(expected):
        if not missing[i]:
            i += 1
            continue
        end = i + 1
        while end < len(expected) and missing[end] and end - i < 100:
            end += 1
        yield expected[i:end]
        i = end


def refresh(db, root, feed, kind, symbol, since, authorized, *, quiet=False):
    """A null feed plans requests without database writes or credentials."""
    stamp = now()
    previous = None
    issuers = feed.issuers if feed else ISSUERS
    if kind not in ENDPOINTS or symbol not in issuers:
        raise PriceError("unknown dataset or ticker")
    if kind == "daily":
        windows = missing_windows(db, symbol, since, stamp)
    else:
        windows = [None]
        table = "finnhub_" + kind
        if db is not None and table in db.execute("show tables").df().name.values:
            previous = db.execute(
                f"select retrieved_at,source_at from {table} where security=? and cik=? order by retrieved_at desc limit 1",
                [symbol, issuers[symbol][0]],
            ).fetchone()
            if previous and pd.Timedelta(0) <= stamp - previous[0] < TTL[kind]:
                if not quiet:
                    print(symbol, kind, "cached")
                return
    planned = False
    for sessions in windows:
        planned = True
        params = {"metric": "all"} if kind == "metrics" else {}
        if sessions is not None:
            params = {
                "resolution": "D",
                "from": int(sessions[0].tz_localize("UTC").timestamp()),
                "to": int(sessions[-1].tz_localize("UTC").timestamp()) + 86399,
            }
        if feed is None:
            print(
                symbol,
                kind,
                "would request",
                params,
                "(premium)" if kind == "daily" else "",
            )
            continue
        data = feed.fetch(kind, symbol, params, candles_authorized=authorized)
        frame = normalize(kind, symbol, data, now(), sessions, issuers=issuers)
        if kind == "quote" and previous:
            if frame.source_at.iloc[0] < previous[1]:
                raise PriceError("out-of-order quote")
            if frame.source_at.iloc[0] == previous[1]:
                if not quiet:
                    print(symbol, kind, "duplicate event skipped")
                continue
        load_finnhub(db, root, kind, frame)
        if not quiet:
            print(symbol, kind, "stored", len(frame))
    if not planned:
        print(symbol, kind, "up to date")


def run(args, db, root, feed):
    failed = False
    for symbol in args.tickers:
        for kind in args.data:
            try:
                refresh(
                    db, root, feed, kind, symbol, args.since, args.authorize_candles
                )
            except FeedError as error:
                print(symbol, kind, str(error))
                return 1
            except PriceError as error:
                print(symbol, kind, str(error))
                failed = True
            except (ValueError, TypeError, OverflowError, KeyError):
                print(symbol, kind, "invalid observations or calendar bounds")
                failed = True
    return int(failed)


def main(argv):
    parser = argparse.ArgumentParser(
        prog="aegis finnhub", description="Incremental private US market capture"
    )
    parser.add_argument("tickers", nargs="+", type=str.upper)
    parser.add_argument("--data", choices=list(ENDPOINTS), nargs="+", default=["quote"])
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        help="First daily session to check (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--authorize-candles",
        action="store_true",
        help="Confirm existing premium daily entitlement and approval",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument(
        "--online",
        action="store_true",
        help="Confirm authorized private use and retention",
    )
    args = parser.parse_args(argv)
    if not set(args.tickers) <= ISSUERS.keys():
        parser.error("unknown ticker, check the Aegis ISSUERS mapping")
    if len(set(args.tickers)) != len(args.tickers) or len(set(args.data)) != len(
        args.data
    ):
        parser.error("duplicate ticker or dataset")
    if args.since and "daily" not in args.data:
        parser.error("--since requires daily")
    if args.online and "daily" in args.data and not args.authorize_candles:
        parser.error("premium daily data requires --authorize-candles")
    root = Path.cwd() / "data"
    catalog = root / "catalog.duckdb"
    if "docs" in {part.lower() for part in root.parts} or any(
        p.is_symlink()
        for p in (root, catalog, root / "bronze", root / "silver", root / "quarantine")
    ):
        parser.error("private local data directory required")
    try:
        if args.dry_run:
            if not catalog.exists():
                return run(args, None, root, None)
            with duckdb.connect(str(catalog), read_only=True) as db:
                return run(args, db, root, None)
        root.mkdir(mode=0o700, exist_ok=True)
        with (
            FileLock(str(root / "writer.lock"), timeout=10),
            duckdb.connect(str(catalog)) as db,
            httpx.Client(timeout=15, trust_env=False) as client,
        ):
            return run(args, db, root, Finnhub(client))
    except (OSError, Timeout, duckdb.Error):
        print("private storage or connection unavailable")
        return 1
