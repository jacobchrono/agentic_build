from concurrent.futures import ThreadPoolExecutor

import pytest

from aegis.ops.store import BudgetExceeded, LeaseLost, Store, digest


def test_atomic_budget_handoff_and_review(tmp_path):
    db = Store(tmp_path / "jobs.db")
    packet = {"symbol": "TEST"}
    run = db.submit(packet, "daily", "local", "test", 10, "day")
    assert db.submit(packet, "daily", "local", "test", 10, "day") == run
    with ThreadPoolExecutor(3) as pool:
        claims = list(pool.map(lambda _: db.claim("local", "test", 1), range(3)))
    (t,) = [c for c in claims if c]
    receipt = db.reserve(t, 10, 15)
    with pytest.raises(BudgetExceeded):
        db.reserve(t, 1, 15)
    db.settle(t, receipt, 3, 4, 5)
    db.finish(t, {}, [("report", "Reporting", {})])
    other = Store(tmp_path / "jobs.db")
    end = other.claim("local", "test", 1)
    assert end["parent"] == t["id"]
    other.finish(end, {}, artifact={"vetoes": []})
    with pytest.raises(PermissionError):
        db.approve(run, "different", "test")
    # Even the correct digest must not qualify an artifact with no committee record.
    with pytest.raises(PermissionError):
        db.approve(run, digest({"vetoes": []}), "test")
    assert db.detail(run)["state"] == "draft"


def test_lease_fencing_retry_and_budget(tmp_path):
    db = Store(tmp_path / "jobs.db")
    key = db.submit({"symbol": "TEST"}, "daily", "local", "test", 100)
    t = db.claim("local", "test", 2, seconds=-1)
    assert not db.claim("local", "test", 1)
    with pytest.raises(LeaseLost):
        db.finish(t, {})
    for attempt in (2, 3):
        with db.transaction() as con:
            con.execute("UPDATE tasks SET ready=0")
        current = db.claim("local", "test", 1)
        assert current["attempt"] == attempt
        with pytest.raises(BudgetExceeded):
            db.reserve(current, 10, 9)
        db.fail(current, "bad input", True)
    assert db.detail(key)["state"] == "failed"


def test_dispatch_has_no_model_credentials(monkeypatch):
    from aegis.ops.model import SDK, Config

    monkeypatch.setenv("AEGIS_PROVIDER", "openai")
    monkeypatch.setenv("AEGIS_MODEL", "test-only")
    monkeypatch.setenv("AEGIS_ALLOW_SPEND", "YES")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    for name in ("INPUT_RATE", "OUTPUT_RATE", "RUN_LIMIT", "MONTH_LIMIT"):
        monkeypatch.setenv("AEGIS_" + name, "1")
    dispatch = Config.env(dispatch_only=True)
    assert dispatch.run_limit == 1
    with pytest.raises(PermissionError):
        SDK(dispatch)
    with pytest.raises(PermissionError):
        Config.env()
