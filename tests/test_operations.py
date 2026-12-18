from concurrent.futures import ThreadPoolExecutor

import pytest

from aegis.ops.store import BudgetExceeded, LeaseLost, Store, digest


def test_private_state_does_not_enter_pages(tmp_path, monkeypatch):
    from aegis.ops import cli, coverage, onboarding

    pages = tmp_path / "DoCs"
    alias = tmp_path / "state"
    pages.mkdir()
    alias.symlink_to(pages, target_is_directory=True)
    for root in (pages, alias):
        monkeypatch.setenv("AEGIS_STATE", str(root / "private"))
        for reader in (cli.database, coverage.directory, onboarding.directory):
            with pytest.raises(ValueError, match="Private"):
                reader()
        with pytest.raises(ValueError, match="Private"):
            Store(root / "direct.sqlite")
    assert not list(pages.iterdir())


def test_private_state_preserves_normal_path_and_rejects_linked_files(
    tmp_path, monkeypatch
):
    from aegis.ops import cli, coverage

    root = tmp_path / "state"
    monkeypatch.setenv("AEGIS_STATE", str(root))
    assert cli.database().path == root / "operations.sqlite"
    assert coverage.directory() == root / "expanded"
    pages = tmp_path / "docs"
    pages.mkdir()
    (root / "expanded").symlink_to(pages, target_is_directory=True)
    with pytest.raises(ValueError, match="Private"):
        coverage.directory()
    for i, suffix in enumerate(("", "-wal", "-shm", "-journal")):
        target = root / f"test{i}.sqlite"
        target.with_name(target.name + suffix).symlink_to(pages / "copy")
        with pytest.raises(ValueError, match="Private"):
            Store(target)
    assert not list(pages.iterdir())


def test_cli_rejects_public_state_before_startup(tmp_path, monkeypatch, capsys):
    from aegis.ops import cli

    root = tmp_path / "docs" / "private"
    monkeypatch.setenv("AEGIS_STATE", str(root))
    monkeypatch.setattr(cli.os, "umask", lambda _: None)
    monkeypatch.setattr("sys.argv", ["aegis-ops", "history"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    message = capsys.readouterr().err
    assert error.value.code == 2 and "private state" in message
    assert str(root) not in message and not root.exists()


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
    from aegis.ops.limits import LOCAL, Budgets
    from aegis.ops.model import SDK, Config

    monkeypatch.setenv("AEGIS_PROVIDER", "openai")
    monkeypatch.setenv("AEGIS_MODEL", "test-only")
    monkeypatch.setenv("AEGIS_ALLOW_SPEND", "YES")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    for name in ("INPUT_RATE", "OUTPUT_RATE", "RUN_LIMIT", "MONTH_LIMIT"):
        monkeypatch.setenv("AEGIS_" + name, "1")
    monkeypatch.delenv("AEGIS_BUDGETS", raising=False)
    with pytest.raises(PermissionError):
        Config.env(dispatch_only=True)
    caps = LOCAL.model_dump()
    for cap in caps.values():
        cap["micro_usd"] = 1
    monkeypatch.setenv("AEGIS_BUDGETS", Budgets.model_validate(caps).model_dump_json())
    dispatch = Config.env(dispatch_only=True)
    assert dispatch.run_limit == 1
    with pytest.raises(PermissionError):
        SDK(dispatch)
    with pytest.raises(PermissionError):
        Config.env()
