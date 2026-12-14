"""Operators can start local workers, enqueue research and sign exact draft hashes."""

import argparse
import asyncio
import getpass
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

from ..public_sources import ISSUERS
from .coverage import available, build
from .evidence import packet, price_evidence
from .store import Store


def database():
    return Store(Path(os.getenv("AEGIS_STATE", "data")) / "operations.sqlite")


async def work(db, cfg):
    from .engine import worker
    from .model import SDK

    await asyncio.gather(*(worker(db, SDK(cfg)) for _ in range(cfg.concurrency)))


def submit(db, cfg, symbol, kind, price_mode=None):
    price = None
    if price_mode:
        import pandas as pd

        from ..daily import csv_prices, fetch_daily

        if cfg.provider != "local":
            raise PermissionError("Price processing requires local inference")
        if price_mode == "daily":
            series, sha = fetch_daily(
                symbol, os.environ.get("ALPHAVANTAGE_API_KEY", "")
            )
            source = "Alpha Vantage daily"
        elif price_mode == "demo":
            series, sha = fetch_daily(symbol, "demo")
            source = "Alpha Vantage daily · IBM demo"
        else:
            raw = Path(price_mode).read_bytes()
            series = csv_prices(raw)[symbol]
            sha = hashlib.sha256(raw).hexdigest()
            source = "Authorized CSV"
        price = price_evidence(symbol, series, source, sha, pd.Timestamp.now(tz="UTC"))
    return db.submit(
        packet(symbol, price=price), kind, cfg.provider, cfg.model, cfg.run_limit
    )


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(prog="aegis-ops")
    sub = p.add_subparsers(dest="command", required=True)
    coverage = sub.add_parser("coverage")
    coverage.add_argument(
        "--roster", type=Path, help="Authorized single-column symbol CSV"
    )
    coverage.add_argument(
        "--online", action="store_true", help="Refresh public SEC data"
    )
    s = sub.add_parser("submit")
    s.add_argument("symbol", choices=sorted(set(ISSUERS) | available()))
    s.add_argument("--kind", choices=["daily", "weekly", "quarterly"], default="weekly")
    s.add_argument("--prices", help="daily, demo (IBM), or authorized CSV path")
    sub.add_parser("worker")
    sub.add_parser("serve")
    c = sub.add_parser("schedule")
    c.add_argument("symbols", nargs="+", choices=sorted(set(ISSUERS) | available()))
    c.add_argument("--watch-sec", action="store_true")
    c.add_argument("--once", action="store_true")
    sub.add_parser("history")
    sub.add_parser("trace").add_argument("run")
    sub.add_parser("verify").add_argument("run")
    a = sub.add_parser("approve")
    a.add_argument("run")
    a.add_argument("sha256")
    args = p.parse_args()
    if args.command == "coverage":
        print(json.dumps(build(args.roster, args.online), indent=2))
        return
    db = database()
    if args.command == "serve":
        import uvicorn

        from .web import application

        uvicorn.run(
            application(db),
            host=os.getenv("AEGIS_BIND", "127.0.0.1"),
            port=int(os.getenv("PORT", "3000")),
            access_log=False,
        )
    elif args.command == "trace":
        print(json.dumps(db.detail(args.run), indent=2))
    elif args.command == "verify":
        from .verification import verify

        print(json.dumps(verify(db.detail(args.run)), indent=2))
    elif args.command == "history":
        print(json.dumps(db.history(), indent=2))
    elif args.command == "approve":
        if (
            not os.isatty(0)
            or input("Type REVIEWED after reading this exact private draft > ")
            != "REVIEWED"
        ):
            p.error("Interactive human review required")
        db.approve(args.run, args.sha256, getpass.getuser())
    else:
        from .model import Config

        cfg = Config.env(dispatch_only=args.command in {"submit", "schedule"})
        if cfg.provider == "disabled" or cfg.model == "none":
            p.error("Configure an explicit model and provider")
        if args.command == "worker":
            asyncio.run(work(db, cfg))
        elif args.command == "submit":
            print(submit(db, cfg, args.symbol, args.kind, args.prices))
        else:
            from .schedule import tick

            while True:
                print(
                    tick(db, cfg, args.symbols, datetime.now(UTC), args.watch_sec),
                    flush=True,
                )
                if args.once:
                    break
                time.sleep(900)
