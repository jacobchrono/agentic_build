"""Private operational health and portable single-node SQLite recovery."""

import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import vetoes
from .limits import Budgets, consumed, windows
from .store import SWITCHES, Store, encode, paused, private_path


def marker(db, name):
    row = db.execute("SELECT value FROM markers WHERE name=?", (name,)).fetchone()
    return json.loads(row[0]) if row else {}


def status(store):
    with store.transaction(False) as db:
        db.execute("BEGIN")
        now = time.time()
        switches = {name: paused(db, name) for name in SWITCHES}
        scheduler = marker(db, "scheduler") or {"state": "unknown"}
        if (
            scheduler["state"] in ("waiting", "polling", "paused")
            and now - scheduler["at"] > 2 * scheduler["config"]["interval"] + 150
        ):
            scheduler["state"] = "stale"
        counts = dict(db.execute("SELECT state,count(*) FROM tasks GROUP BY state"))
        expired = db.execute(
            "SELECT count(*) FROM tasks WHERE state='active' AND lease<=?", (now,)
        ).fetchone()[0]
        failures = [
            dict(row)
            for row in db.execute(
                """SELECT run,task,at,json_extract(detail,'$.error') AS reason
            FROM events WHERE type='failed' ORDER BY id DESC LIMIT 20"""
            )
        ]
        holds = db.execute("SELECT count(*) FROM usage WHERE settled=0").fetchone()[0]
        alerts = []
        budgets = {}
        config = marker(db, "worker_config")
        if config:
            limits = Budgets.model_validate(config["budgets"])
            budgets["task_limit"] = limits.task.model_dump()
            for name, ident, start in windows(now):
                cap = getattr(limits, name).model_dump()
                used = consumed(db, ident, start)
                budgets[name] = {
                    "limit": cap,
                    "used": used,
                    "remaining": {k: max(0, v - used[k]) for k, v in cap.items()},
                }
                for key, limit in cap.items():
                    if (limit or used[key]) and used[key] >= limit * 0.8:
                        alerts.append(f"{name} {key}")
        if holds:
            alerts.append("Unsettled usage")
        if any(row["reason"] == "BudgetExceeded" for row in failures):
            alerts.append("Recent budget refusal")
        stale = {}
        for row in db.execute("""
            SELECT symbol,evidence FROM (
                SELECT symbol,evidence,row_number() OVER (PARTITION BY symbol ORDER BY created DESC,rowid DESC) AS n FROM runs
            ) WHERE n=1"""):
            try:
                blocks = vetoes(
                    json.loads(row["evidence"]), datetime.fromtimestamp(now, UTC)
                )
                reasons = [
                    v
                    for v in blocks
                    if v.startswith(("Stale", "Price freshness", "New filing"))
                ]
            except (TypeError, ValueError, KeyError, IndexError):
                reasons = ["Evidence unavailable"]
            if reasons:
                stale[row["symbol"]] = reasons
        settings = scheduler.get("config", {})
        if settings.get("market_at", "off") != "off":
            for symbol in settings["symbols"]:
                stamp = marker(db, "quote:" + symbol).get("source_at")
                if not stamp or not 0 <= now - stamp <= 4 * 86400:
                    stale.setdefault(symbol, []).append(
                        "Missing, stale or future quote"
                    )
        return {
            "paused": switches,
            "queue": counts,
            "expired_leases": expired,
            "recent_failures": failures,
            "unsettled": holds,
            "scheduler": scheduler,
            "last_worker": config or None,
            "budgets": budgets or None,
            "budget_alerts": alerts,
            "data_alerts": stale,
        }


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_snapshot(path, expected_sha=None):
    sha = checksum(path)
    if expected_sha is not None and sha != expected_sha:
        raise ValueError("Snapshot mismatch")
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        if (
            db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("Damaged database")
        count = 0
        for row in db.execute("SELECT id FROM runs"):
            Store.read_detail(db, row["id"])
            count += 1
        return {
            "format": 1,
            "sha256": sha,
            "runs": count,
            "worker_config": bool(marker(db, "worker_config")),
            "scheduler_config": bool(marker(db, "scheduler")),
        }


def backup(store, destination: Path):
    """Include frozen evidence, reports, leases, receipts, controls and non-secret settings."""
    private_path(destination).mkdir(mode=0o700, parents=True, exist_ok=False)
    target = destination / "operations.sqlite"
    with store.transaction(False) as db, closing(sqlite3.connect(target)) as copy:
        db.backup(copy)
        copy.execute("PRAGMA journal_mode=DELETE")
    target.chmod(0o600)
    manifest = inspect_snapshot(target)
    reader = store.path.parent / "reader.html"
    if reader.is_symlink():
        raise ValueError("Linked reports are excluded")
    if reader.is_file():
        report = destination / reader.name
        shutil.copyfile(reader, report)
        report.chmod(0o600)
        manifest["reader_sha256"] = checksum(report)
    (destination / "manifest.json").write_text(encode(manifest), encoding="utf-8")
    return manifest


def restore(source: Path, destination: Path):
    """Validate a staged copy and engage every interlock before making it available."""
    private_path(source)
    private_path(destination)
    data, manifest = source / "operations.sqlite", source / "manifest.json"
    if (
        any(path.is_symlink() for path in (source, data, manifest, destination))
        or destination.exists()
    ):
        raise ValueError("Fresh private directory required")
    expected = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(expected, dict) or not isinstance(expected.get("sha256"), str):
        raise TypeError("Invalid manifest")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staging = Path(tmp) / "state"
        staging.mkdir(mode=0o700)
        target = staging / "operations.sqlite"
        shutil.copyfile(data, target)
        target.chmod(0o600)
        if "reader_sha256" in expected:
            reader = source / "reader.html"
            if reader.is_symlink():
                raise ValueError("Linked reports are excluded")
            report = staging / reader.name
            shutil.copyfile(reader, report)
            report.chmod(0o600)
            if checksum(report) != expected.pop("reader_sha256"):
                raise ValueError("Report mismatch")
        if inspect_snapshot(target, expected["sha256"]) != expected:
            raise ValueError("Snapshot mismatch")
        store = Store(target)
        store.control("all", True)
        with store.transaction() as db:
            # The DuckDB warehouse has a separate recovery procedure.
            db.execute("DELETE FROM markers WHERE name LIKE 'quote:%'")
            settings = marker(db, "scheduler")
        if settings:
            store.marker("scheduler", {**settings, "state": "stopped"})
        os.rename(staging, destination)
    return {"runs": expected["runs"], "paused": True}
