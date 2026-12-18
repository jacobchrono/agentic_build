"""Private entry point. Never run a continuous queue processor or scheduler here."""

import argparse
import asyncio
import getpass
import json
import os
import sqlite3
import sys
from contextlib import chdir
from pathlib import Path

import httpx
from filelock import FileLock, Timeout

from . import network
from .ops import cli
from .ops.evidence import SNAPSHOT
from .ops.inventory import coverage
from .ops.recovery import models, recover, save
from .ops.store import private_path
from .paths import PROJECT, outside_project, private_home


def serve(home, port):
    import uvicorn

    from .ops.web import application

    if not os.environ.get("AEGIS_OPS_TOKEN"):
        if not sys.stdin.isatty():
            raise PermissionError("Operations password required")
        os.environ["AEGIS_OPS_TOKEN"] = getpass.getpass(
            "Operator password (at least 32 random ASCII characters) > "
        )
    token = os.environ["AEGIS_OPS_TOKEN"]
    if not token.isascii() or not token.isprintable():
        raise ValueError("Use printable ASCII")
    flag = home / ".request-stop"

    class LocalServer(uvicorn.Server):
        async def on_tick(self, counter):
            return flag.exists() or await super().on_tick(counter)

    with FileLock(str(home / ".console.lock"), timeout=0):
        flag.unlink(missing_ok=True)
        app = application(cli.database())
        os.environ.pop("AEGIS_OPS_TOKEN", None)
        server = LocalServer(
            uvicorn.Config(
                app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False
            )
        )
        print(
            f"Open http://127.0.0.1:{port}/library as operator. Ctrl+C to stop.",
            flush=True,
        )
        try:
            server.run()
        finally:
            flag.unlink(missing_ok=True)
            print("Blocked socket events", network.BLOCKED, flush=True)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description="Aegis 1.0 · Offline Stable")
    actions = parser.add_subparsers(dest="command", required=True)
    for name in (
        "doctor",
        "health",
        "start",
        "stop",
        "inventory",
        "verify",
        "demo",
        "reports",
        "status",
    ):
        actions.add_parser(name)
    for name in ("value", "ops", "data"):
        actions.add_parser(name, add_help=False).add_argument(
            "args", nargs=argparse.REMAINDER
        )
    research = actions.add_parser("research")
    research.add_argument("--csv", type=Path)
    research.add_argument("--authorized", action="store_true")
    backup = actions.add_parser("backup")
    backup.add_argument("destination", type=Path)
    backup.add_argument("--authorized", action="store_true", required=True)
    restore = actions.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = (
        parser.parse_args()
        if sys.argv[1:2] not in (["value"], ["ops"], ["data"])
        else argparse.Namespace(command=sys.argv[1], args=sys.argv[2:])
    )
    if not network.OFFLINE:
        parser.error("Offline profile required")
    cmd = args.command
    try:
        if cmd == "data":
            from .data_cli import run

            return run(args.args)
        if cmd == "restore":
            outside_project(args.destination)
            print(
                json.dumps(recover(args.source.absolute(), args.destination.absolute()))
            )
            return
        if cmd == "verify":
            from tempfile import TemporaryDirectory

            import pytest

            os.chdir(PROJECT)
            os.environ.pop("AEGIS_OPS_TOKEN", None)
            with TemporaryDirectory() as sandbox:
                os.environ["AEGIS_HOME"] = str(Path(sandbox) / "home")
                os.environ["AEGIS_STATE"] = str(Path(sandbox) / "home/data")
                raise SystemExit(
                    pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", "tests"])
                )
        try:
            home = private_path(private_home())
        except ValueError as exc:
            parser.error(str(exc))
        if cmd == "backup":
            outside_project(args.destination)
            if not (home / "data").is_dir():
                parser.error("No existing data to back up. Check AEGIS_HOME.")
        if cmd in {"stop", "status", "ops"} and not (home / "data").is_dir():
            parser.error("Check AEGIS_HOME or run doctor first")
        if cmd not in {"inventory", "health"}:
            home.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt" and home.exists() and home.stat().st_mode & 0o077:
            parser.error("Private home must be accessible only to its owner (0700)")
        for name in (
            "data",
            "outputs",
            "inputs",
            "models",
            ".console.lock",
            ".request-stop",
        ):
            if (home / name).is_symlink() or (home / name).is_junction():
                parser.error("Linked state locations are unsafe")
        state = home / "data"
        if cmd not in {"inventory", "health"}:
            state.mkdir(mode=0o700, exist_ok=True)
        os.environ["AEGIS_STATE"] = str(state)
        port = int(os.getenv("AEGIS_PORT", "3000"))
        if not 1024 <= port <= 65535:
            raise ValueError("Invalid port")
        if cmd == "stop":
            (home / ".request-stop").touch(mode=0o600)
            print("Stop requested for this private console")
            return
        if cmd == "health":
            print(
                httpx.get(f"http://127.0.0.1:{port}/health", trust_env=False, timeout=3)
                .raise_for_status()
                .json()["status"]
            )
            return
        if cmd == "backup":
            with FileLock(str(home / ".console.lock"), timeout=0):
                print(
                    json.dumps(
                        save(
                            home,
                            args.destination.absolute(),
                            authorized=args.authorized,
                        )
                    )
                )
            return
        if cmd == "status":
            sys.argv = ["aegis-ops", "status"]
            cli.main()
            return
        if cmd == "ops":
            if not args.args or args.args[0] not in {
                "history",
                "verify",
                "trace",
                "approve",
                "submit",
                "worker",
                "schedule",
                "coverage",
                "pause",
                "resume",
                "status",
            }:
                parser.error("Use a documented local operations command")
            if any(
                x.split("=")[0]
                in {
                    "--online",
                    "--watch-sec",
                    "--market-at",
                    "--authorize-quotes",
                    "--quotes",
                }
                for x in args.args
            ):
                parser.error("External schedules and downloads disabled")
            if args.args[0] in {"worker", "schedule"} and "--once" not in args.args:
                parser.error("Use --once")
            os.environ["AEGIS_PROVIDER"] = "local"
            sys.argv = ["aegis-ops", *args.args]
            cli.main()
            return
        for asset in (
            "snapshot.json",
            "bonds.json",
            "style.css",
            "index.html",
            "app.js",
            "mark.svg",
        ):
            path = SNAPSHOT.with_name(asset)
            if not path.is_file() or path.is_symlink():
                parser.error("Missing or linked dashboard asset " + asset)
        if cmd in {"inventory", "doctor", "start"}:
            info = coverage(state)
            if cmd == "start":
                serve(home, port)
                return
            if cmd == "doctor":
                import platform
                import shutil

                db = cli.database()
                with db.transaction(False) as con:
                    if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise ValueError("Database integrity error")
                info = {k: v for k, v in info.items() if k != "issuers"}
                info.update(
                    offline=True,
                    python=platform.python_version(),
                    models=models(home),
                    llama_server=bool(shutil.which("llama-server")),
                    home=str(home),
                    sqlite="ok",
                )
            print(json.dumps(info, indent=2))
            return
        if cmd == "demo":
            from .ops.demo import Scripted
            from .ops.engine import worker

            db = cli.database()
            if db.paused("workers") or db.paused("assignments"):
                parser.error("Assignments or workers paused")
            run = cli.submit(db, Scripted.cfg, "IBM", "weekly")
            asyncio.run(worker(db, Scripted(), once=True))
            trace = db.detail(run)
            print("MOCK · No inference or approval", run, trace["state"])
            if trace["state"] != "draft":
                raise RuntimeError("Incomplete demonstration")
            return
        if cmd == "value":
            from .valuation_cli import main as value

            for i, arg in enumerate(args.args):
                if i and args.args[i - 1] in ("--market", "--inputs"):
                    args.args[i] = str(Path(arg).absolute())
                elif arg.startswith(("--inputs=", "--market=")):
                    name, path = arg.split("=", 1)
                    args.args[i] = name + "=" + str(Path(path).absolute())
            with chdir(home):
                value(args.args)
        if cmd == "reports":
            from .cli import main as analyze

            with chdir(home):
                sys.argv = ["aegis", "demo", "--offline"]
                analyze()
        if cmd == "research":
            import pandas as pd

            from .research import generate

            folder = state / "reports"
            if folder.is_symlink():
                raise ValueError("Linked reports")
            folder.mkdir(mode=0o700, exist_ok=True)
            now = pd.Timestamp.now(tz="UTC")
            if args.csv and (
                not args.authorized or args.csv.is_symlink() or not args.csv.is_file()
            ):
                parser.error("A regular authorized local CSV is required")
            html, _, errors = generate([], None, args.csv, now, SNAPSHOT.read_bytes())
            path = folder / now.strftime("draft-%Y%m%dT%H%M%S%fZ.html")
            with path.open("x", encoding="utf-8") as out:
                out.write(html)
            print(path)
            if errors:
                parser.error("Some forecasts withheld. See the dated draft.")
    except (
        Timeout,
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        sqlite3.Error,
        httpx.HTTPError,
    ) as error:
        parser.error(
            f"{type(error).__name__} — check private paths, assets, authorization and service status"
        )
