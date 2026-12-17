"""Only offline workers, isolated private stores and mocked provider responses."""

import asyncio
import json
import secrets
from datetime import UTC, datetime
from threading import Event

import pytest
from fastapi.testclient import TestClient
from test_committee import Scripted, offline_run
from test_finnhub import FRIDAY, quote

from aegis import finnhub
from aegis.ops import cli, schedule
from aegis.ops.engine import worker
from aegis.ops.limits import LOCAL, BudgetExceeded, Budgets
from aegis.ops.maintenance import backup, restore, status
from aegis.ops.model import SDK, Config
from aegis.ops.store import Store, Suspended
from aegis.ops.verification import verify
from aegis.ops.web import application


def limits(scope, metric, value):
    data = LOCAL.model_dump()
    for cap in data.values():
        cap["micro_usd"] = 100
    data[scope][metric] = value
    return Budgets.model_validate(data)


@pytest.mark.parametrize("scope", ["task", "day", "month"])
@pytest.mark.parametrize("metric", ["seconds", "micro_usd", "tools", "tokens"])
def test_admission_survives_reopen(tmp_path, scope, metric):
    db = Store(tmp_path / "state.sqlite")
    cap = limits(scope, metric, 1)
    db.submit({"symbol": "TEST"}, "daily", "mock", "offline", 100)
    first = db.claim("mock", "offline", 2)
    db.begin_attempt(first, cap, 1)
    db.reserve(first, 1, 100, tokens=1, budgets=cap)
    db.emit(first, "tool_call", {})
    db = Store(db.path)
    if scope == "task":
        other = first
    else:
        db.submit({"symbol": "TEST"}, "weekly", "mock", "offline", 100)
        other = db.claim("mock", "offline", 2)
        if metric != "seconds":
            db.begin_attempt(other, cap, 1)
    with pytest.raises(BudgetExceeded, match=f"{scope} {metric}"):
        if metric == "seconds":
            db.begin_attempt(other, cap, 1)
        elif metric == "tools":
            db.emit(other, "tool_call", {})
        else:
            db.reserve(other, 1, 100, tokens=1, budgets=cap)


def test_receipt_utc_boundary_alerts_and_failure(tmp_path):
    db = Store(tmp_path / "state.sqlite")
    cap = limits("day", "tokens", 10)
    db.marker("worker_config", Config(budgets=cap).execution())
    db.submit({"symbol": "TEST"}, "weekly", "mock", "offline", 100)
    t = db.claim("mock", "offline", 1)
    charge = db.reserve(t, 7, 100, tokens=10, budgets=cap)
    report = status(db)
    assert report["unsettled"] == 1 and "day tokens" in report["budget_alerts"]
    db.settle(t, charge, 1, 1, 2)
    assert status(db)["budgets"]["day"]["remaining"]["tokens"] == 8
    with db.transaction() as conn:
        conn.execute("UPDATE usage SET at=0")
    db.fail(t, "BudgetExceeded", False)
    report = status(db)
    assert report["budgets"]["month"]["used"]["tokens"] == 0
    assert report["recent_failures"][0]["reason"] == "BudgetExceeded"
    assert report["queue"] == {"failed": 1}
    assert "Recent budget refusal" in report["budget_alerts"]


def test_routing_and_fail_closed(monkeypatch):
    monkeypatch.setenv("AEGIS_PROVIDER", "local")
    monkeypatch.setenv("AEGIS_MODEL", "offline")
    monkeypatch.setenv("AEGIS_ROLE_MODELS", '{"Challenge":"review"}')
    monkeypatch.setenv("AEGIS_ROLE_PROVIDERS", '{"Challenge":"openai"}')
    monkeypatch.delenv("AEGIS_ALLOW_SPEND", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    for name in ("INPUT_RATE", "OUTPUT_RATE", "RUN_LIMIT", "MONTH_LIMIT"):
        monkeypatch.setenv("AEGIS_" + name, "100")
    monkeypatch.setenv("AEGIS_BUDGETS", limits("day", "tokens", 10).model_dump_json())
    with pytest.raises(PermissionError):
        Config.env(dispatch_only=True)
    monkeypatch.setenv("AEGIS_ALLOW_SPEND", "YES")
    with pytest.raises(PermissionError):
        Config.env()
    secret = secrets.token_hex()
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    cfg = Config.env()
    assert set(SDK(cfg).models) == {("local", "offline"), ("openai", "review")}
    assert secret not in json.dumps(cfg.execution())
    for malformed in (
        "{}",
        "not JSON",
        LOCAL.model_dump_json().replace("16000", "false"),
    ):
        monkeypatch.setenv("AEGIS_BUDGETS", malformed)
        with pytest.raises(ValueError, match="configuration"):
            Config.env()
    monkeypatch.setenv("AEGIS_BUDGETS", LOCAL.model_dump_json())
    with pytest.raises(PermissionError):
        Config.env()


def test_control_fencing_and_drain(tmp_path):
    db = Store(tmp_path / "ops.sqlite")
    db.control("all", True)
    db = Store(db.path)
    with pytest.raises(Suspended):
        db.submit({"symbol": "TEST"}, "weekly", "mock", "offline", 5)
    db.control("assignments", False)
    with pytest.raises(Suspended):
        db.submit({"symbol": "TEST"}, "weekly", "mock", "offline", 5, scheduled=True)
    db.submit({"symbol": "TEST"}, "weekly", "mock", "offline", 5)
    assert db.claim("mock", "offline", 1) is None
    db.control("workers", False)
    assert db.claim("mock", "offline", 1, hosted=True) is None
    t = db.claim("mock", "offline", 1)
    with pytest.raises(Suspended):
        db.reserve(t, 1, 5)
    db.control("workers", True)
    db.finish(t, {}, [("review", "Risk", {})])
    assert status(db)["queue"] == {"done": 1, "queued": 1}
    db.control("all", False)
    assert db.claim("mock", "offline", 1)["stage"] == "review"


def test_stop_after_current_stage_then_resume(tmp_path):
    db = Store(tmp_path / "ops.sqlite")
    stop = Event()

    class Drain(Scripted):
        async def ask(self, *args, **kwargs):
            stop.set()
            return await super().ask(*args, **kwargs)

    key = cli.submit(db, Scripted.cfg, "IBM", "weekly")
    asyncio.run(worker(db, Drain(), once=True, stop=stop))
    assert status(db)["queue"] == {"done": 1, "queued": 1}
    db = Store(db.path)
    asyncio.run(worker(db, Scripted(), once=True))
    assert db.detail(key)["state"] == "draft"
    assert db.detail(key)["tasks"][0]["attempt"] == 1


def test_custom_schedule_pause_and_idempotency(tmp_path):
    db = Store(tmp_path / "ops.sqlite")
    now = datetime(2026, 10, 2, 9, 15, tzinfo=UTC)
    plan = schedule.Schedule(
        weekday=4,
        quarter_day=2,
        weekly_at="09:15",
        daily_at="off",
        quarterly_at="09:00",
    )
    assert [k for k, _ in schedule.periodic(now, plan)] == ["weekly", "quarterly"]
    with pytest.raises(ValueError):
        schedule.Schedule(daily_at="24:00")
    run = schedule.tick(db, Scripted.cfg, ["IBM"], now, plan=plan)
    assert schedule.tick(Store(db.path), Scripted.cfg, ["IBM"], now, plan=plan) == run
    assert len(db.history()) == 2
    db.control("schedules", True)
    assert schedule.tick(db, Scripted.cfg, ["IBM"], now, plan=plan) == []


def test_market_refresh_uses_private_writer_once(tmp_path, monkeypatch):
    db = Store(tmp_path / "operations.sqlite")
    plan = schedule.Schedule(
        daily_at="off", weekly_at="off", quarterly_at="off", market_at="22:00"
    )
    args = (db, Config(), ["IBM"], plan, Event())
    with pytest.raises(PermissionError):
        schedule.poll(*args, once=True)
    key = secrets.token_hex()
    monkeypatch.setenv("FINNHUB_API_KEY", key)
    monkeypatch.setattr(finnhub, "now", lambda: FRIDAY)
    monkeypatch.setattr(
        schedule,
        "datetime",
        type("Clock", (), {"now": staticmethod(lambda tz: FRIDAY.to_pydatetime())}),
    )
    calls = []

    def fetch(self, kind, symbol, params, **kw):
        calls.append((kind, symbol))
        return quote()

    monkeypatch.setattr(finnhub.Finnhub, "fetch", fetch)
    for _ in range(2):
        assert schedule.poll(*args, once=True, authorize_quotes=True) == []
    assert calls == [("quote", "IBM")]
    assert not db.history() and (tmp_path / "catalog.duckdb").is_file()
    data = status(db)
    assert data["scheduler"]["state"] == "once" and key not in json.dumps(data)
    assert "IBM" in data["data_alerts"]
    db.marker("scheduler", {**data["scheduler"], "at": 0, "state": "waiting"})
    assert status(db)["scheduler"]["state"] == "stale"


def test_private_backup_restore_and_review(tmp_path, monkeypatch):
    db, trace = offline_run(tmp_path, monkeypatch)
    (tmp_path / "reader.html").write_text("Offline report fixture", encoding="utf-8")
    key = trace["id"]
    db.approve(key, trace["artifact_hash"], "test reviewer")
    schedule.poll(
        db,
        Scripted.cfg,
        ["IBM"],
        schedule.Schedule(daily_at="off", weekly_at="off", quarterly_at="off"),
        Event(),
        once=True,
    )
    target = tmp_path / "backup"
    manifest = backup(db, target)
    assert (
        manifest["runs"] == 1
        and manifest["worker_config"]
        and manifest["scheduler_config"]
    )
    dest = tmp_path / "new"
    assert restore(target, dest) == {"paused": True, "runs": 1}
    recovered = Store(dest / "operations.sqlite")
    assert (dest / "reader.html").read_text(
        encoding="utf-8"
    ) == "Offline report fixture"
    assert recovered.detail(key) == db.detail(key)
    assert verify(recovered.detail(key))["artifact_hash"] == trace["artifact_hash"]
    health = status(recovered)
    assert all(health["paused"].values()) and health["scheduler"]["state"] == "stopped"
    assert health["last_worker"] == status(db)["last_worker"]
    assert health["budgets"] == status(db)["budgets"]
    with pytest.raises(ValueError):
        restore(target, dest)
    with pytest.raises(ValueError):
        backup(db, tmp_path / "docs" / "export")
    with (target / "operations.sqlite").open("ab") as out:
        out.write(b"corrupt")
    with pytest.raises(ValueError):
        restore(target, tmp_path / "broken")
    assert not (tmp_path / "broken").exists()


def test_private_monitoring(tmp_path, monkeypatch):
    token = secrets.token_hex()
    monkeypatch.setenv("AEGIS_OWNER_PREVIEW", "1")
    monkeypatch.setenv("AEGIS_OPS_TOKEN", token)
    db = Store(tmp_path / "ops.sqlite")
    with TestClient(application(db)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/api/status").status_code == 401
        response = client.get("/api/status", auth=("operator", token))
        assert response.json()["scheduler"]["state"] == "unknown"
        assert response.json()["budgets"] is None
        assert (
            "no-store" in response.headers["cache-control"]
            and token not in response.text
        )


def test_crashed_worker_retries_with_reserved_time(tmp_path):
    db = Store(tmp_path / "ops.sqlite")
    run = cli.submit(db, Scripted.cfg, "IBM", "weekly")
    original = db.claim("mock", "offline-test", 1)
    assert db.begin_attempt(original, LOCAL, 230) == 230
    with db.transaction() as conn:
        conn.execute("UPDATE runtime SET at=at-241")
        conn.execute("UPDATE tasks SET lease=0")
    reopened = Store(db.path)
    assert status(reopened)["expired_leases"] == 1
    assert reopened.claim("mock", "offline-test", 1) is None
    with reopened.transaction() as conn:
        conn.execute("UPDATE tasks SET ready=0")
    asyncio.run(worker(reopened, Scripted(), once=True))
    trace = reopened.detail(run)
    assert trace["state"] == "draft"
    assert trace["tasks"][0]["attempt"] == 2
    with reopened.transaction(False) as conn:
        assert (
            conn.execute(
                "SELECT seconds FROM runtime WHERE attempt=1 AND task=?",
                (original["id"],),
            ).fetchone()[0]
            == 230
        )


def test_scheduler_failure_redacts_response(tmp_path, monkeypatch):
    db = Store(tmp_path / "ops.sqlite")
    plan = schedule.Schedule(
        daily_at="off", weekly_at="off", quarterly_at="off", watch_sec=True
    )

    def failed(url):
        raise ValueError("private provider response")

    monkeypatch.setattr(schedule, "request", failed)
    errors = schedule.poll(db, Scripted.cfg, ["IBM"], plan, Event(), once=True)
    assert errors == [{"symbol": "IBM", "action": "research", "error": "ValueError"}]
    assert "private provider response" not in json.dumps(status(db))
    assert not db.history()


def test_refuse_changed_configuration_before_inference(tmp_path):
    db = Store(tmp_path / "ops.sqlite")
    cfg = Config(
        provider="mock", model="offline-test", budgets=limits("task", "tools", 1)
    )
    run = cli.submit(db, cfg, "IBM", "daily")
    asyncio.run(worker(db, Scripted(), once=True))
    trace = db.detail(run)
    assert trace["state"] == "failed"
    assert trace["events"][-1]["detail"]["error"] == "PermissionError"
    assert not trace["usage"]
