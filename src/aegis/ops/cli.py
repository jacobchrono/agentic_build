"""Operators can start local workers, enqueue research and sign exact draft hashes."""

import argparse
import asyncio
import getpass
import hashlib
import json
import os
import signal
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Event

from filelock import Timeout

from ..network import OFFLINE
from ..public_sources import ISSUERS
from .coverage import available
from .evidence import packet, price_evidence
from .maintenance import backup, restore, status
from .onboarding import configure, execute
from .schedule import Schedule, poll
from .store import SWITCHES, Store, Suspended, state_directory


def database():
    return Store(state_directory() / "operations.sqlite")


def _read_state(parser, load):
    """Keep private paths and index contents out of CLI startup errors."""
    try:
        return load()
    except (OSError, sqlite3.Error, ValueError, RuntimeError, KeyError, TypeError):
        parser.error("Check the private state directory, database and coverage index")


@contextmanager
def shutdown():
    stop = Event()
    previous = {
        sig: signal.signal(sig, lambda *_: stop.set())
        for sig in (signal.SIGTERM, signal.SIGINT)
    }
    try:
        yield stop
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


async def work(db, cfg, stop, once):
    from .engine import worker
    from .model import SDK

    await asyncio.gather(
        *(worker(db, SDK(cfg), once=once, stop=stop) for _ in range(cfg.concurrency))
    )


def submit(db, cfg, symbol, kind, price_mode=None):
    if db.paused("assignments"):
        raise Suspended("New assignments paused")
    price = None
    if price_mode:
        import pandas as pd

        from ..daily import csv_prices, fetch_daily

        if cfg.provider != "local" or cfg.hosted:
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
        packet(symbol, price=price),
        kind,
        cfg.provider,
        cfg.model,
        cfg.run_limit,
        execution=cfg.execution(),
    )


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(prog="aegis-ops")
    sub = p.add_subparsers(dest="command", required=True)
    coverage = sub.add_parser("coverage")
    configure(coverage)
    sub.add_parser("status")
    for command in ("pause", "resume"):
        sub.add_parser(command).add_argument("scope", choices=(*SWITCHES, "all"))
    sub.add_parser("backup").add_argument("destination", type=Path)
    recovery = sub.add_parser("restore")
    recovery.add_argument("source", type=Path)
    recovery.add_argument("destination", type=Path)
    s = sub.add_parser("submit")
    s.add_argument("symbol")
    s.add_argument("--kind", choices=["daily", "weekly", "quarterly"], default="weekly")
    s.add_argument("--prices", help="daily, demo (IBM), or authorized CSV path")
    sub.add_parser("worker").add_argument("--once", action="store_true")
    sub.add_parser("serve")
    c = sub.add_parser("schedule")
    c.add_argument("symbols", nargs="+")
    for name, field in Schedule.__dataclass_fields__.items():
        if name != "watch_sec":
            c.add_argument(
                "--" + name.replace("_", "-"),
                default=field.default,
                type=type(field.default),
            )
    c.add_argument("--authorize-quotes", action="store_true")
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
        try:
            result = execute(args)
        except (ValueError, OSError, RuntimeError) as exc:
            p.error(str(exc))
        print(json.dumps(result, indent=2))
        return
    if args.command == "restore":
        print(
            json.dumps(_read_state(p, lambda: restore(args.source, args.destination)))
        )
        return
    db = _read_state(p, database)
    if args.command in {"pause", "resume"}:
        db.control(args.scope, args.command == "pause")
        return
    if args.command == "status":
        print(json.dumps(_read_state(p, lambda: status(db)), indent=2))
        return
    if args.command == "backup":
        print(json.dumps(_read_state(p, lambda: backup(db, args.destination))))
        return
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

        try:
            plan = None
            if args.command in {"submit", "schedule"}:
                symbols = [args.symbol] if args.command == "submit" else args.symbols
                if len(set(symbols)) != len(symbols) or set(symbols) - (
                    set(ISSUERS) | _read_state(p, available)
                ):
                    p.error("Unknown or duplicate symbol")
            if args.command == "schedule":
                plan = Schedule(
                    **{
                        name: getattr(args, name)
                        for name in Schedule.__dataclass_fields__
                    }
                )
            if plan and not plan.research:
                if plan.market_at == "off":
                    p.error("All schedules are off")
                cfg = Config()
            else:
                cfg = Config.env(dispatch_only=args.command in {"submit", "schedule"})
                if cfg.provider == "disabled" or cfg.model == "none":
                    p.error("Configure an explicit model and provider")
            if OFFLINE and (
                cfg.hosted or (plan and (plan.watch_sec or plan.market_at != "off"))
            ):
                p.error(
                    "Only local research and snapshot scheduling are available offline"
                )
            if args.command == "submit":
                print(submit(db, cfg, args.symbol, args.kind, args.prices))
                return
            with shutdown() as stop:
                if args.command == "worker":
                    asyncio.run(work(db, cfg, stop, args.once))
                else:
                    failures = poll(
                        db,
                        cfg,
                        args.symbols,
                        plan,
                        stop,
                        once=args.once,
                        authorize_quotes=args.authorize_quotes,
                    )
                    if failures:
                        p.error("Scheduler errors recorded in status")
        except (PermissionError, ValueError, Timeout):
            p.error(
                "Check controls, routing, authorization, budgets, inputs and scheduler settings"
            )
