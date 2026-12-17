"""Private operations endpoint contracts. Never start a model from an HTTP request."""

import pytest
from fastapi.testclient import TestClient

from aegis.ops.store import Store
from aegis.ops.web import application


def test_private_console(tmp_path, monkeypatch):
    monkeypatch.delenv("AEGIS_OWNER_PREVIEW", raising=False)
    monkeypatch.delenv("AEGIS_OPS_TOKEN", raising=False)
    db = Store(tmp_path / "private.db")
    with pytest.raises(PermissionError):
        application(db)
    password = "test-only" * 5
    monkeypatch.setenv("AEGIS_OPS_TOKEN", password)
    client = TestClient(application(db))
    assert client.get("/health").status_code == 200
    for path in ("/", "/api/runs", "/reader", "/assets/app.js"):
        assert client.get(path).status_code == 401
    client.auth = ("operator", password)
    assert client.get("/").headers["cache-control"] == "private, no-store"
    assert client.get("/api/runs").json() == {"runs": [], "reader": False}
    key = db.submit({"symbol": "TEST"}, "daily", "mock", "test", 0)
    path = "/api/runs/" + key
    lease = db.claim("mock", "test", 1)
    data = client.get(path).json()
    assert data["tasks"][0]["state"] == "active"
    assert lease["token"] not in str(data)
    trace = client.get(path + "/trace")
    assert trace.json() == data
    assert "attachment" in trace.headers["content-disposition"]
    assert client.get(path + "/report").status_code == 404
    assert client.get("/reader").status_code == 404
    assert client.get("/api/runs/fake").status_code == 404
    assert client.post(path + "/approve").status_code == 404
    assert client.post(path).status_code == 405
    with db.transaction() as con:
        con.execute("UPDATE runs SET evidence='{}'")
    assert client.get(path + "/trace").status_code == 409


@pytest.fixture
def private_client(monkeypatch):
    monkeypatch.delenv("AEGIS_OWNER_PREVIEW", raising=False)
    token = "offline-test-only" * 3
    monkeypatch.setenv("AEGIS_OPS_TOKEN", token)

    def make(db):
        client = TestClient(application(db))
        client.auth = ("operator", token)
        return client

    return make


def test_overview_lease_expiry_holds_and_failures(
    private_client, tmp_path, monkeypatch
):
    import time
    from types import SimpleNamespace

    from aegis.ops import console
    from aegis.ops.model import Policy

    db = Store(tmp_path / "private.db")
    monkeypatch.setenv("AEGIS_MONTH_LIMIT", "220")
    with private_client(db) as client:
        assert not client.get("/api/overview").json()["runs"]
        key = db.submit({"symbol": "TEST"}, "daily", "local", "test", 100)
        path = f"/api/runs/{key}/inspection"
        for url in ("/api/overview", path):
            assert client.get(url, auth=None).status_code == 401
            assert client.post(url).status_code == 405
            assert client.get(url).headers["cache-control"] == "private, no-store"
        task = db.claim("local", "test", 1, seconds=60)
        db.emit(task, "committee_policy", Policy(max_tokens=200).model_dump())
        charge = db.reserve(task, 70, 220, tokens=150)
        db.settle(task, charge, 10, 15, 20)
        db.reserve(task, 40, 220, tokens=60)
        snap = client.get("/api/overview").json()
        assert (snap["month_used"], snap["month_limit"]) == (60, 220)
        run = snap["runs"][0]
        assert run["status"] == "active"
        assert run["input"] == 10 and run["output"] == 15
        assert run["estimate"] == 20 and run["reserved"] == 40
        assert run["reserved_tokens"] == 60 and run["tasks"][0]["open"] == 1
        assert task["token"] not in str(snap) + client.get(path).text
        later = time.time() + 70
        monkeypatch.setattr(console, "time", SimpleNamespace(time=lambda: later))
        assert client.get("/api/overview").json()["runs"][0]["status"] == "expired"
        db.fail(task, "BudgetExceeded", False)
        failed = client.get("/api/overview").json()["runs"][0]
        assert failed["status"] == "failed"
        assert failed["failure"]["detail"]["error"] == "BudgetExceeded"
        assert failed["ended"] == failed["failure"]["at"]
        with db.transaction() as connection:
            connection.execute("UPDATE runs SET evidence='{}'")
        assert client.get(path).status_code == 409
        assert client.get("/api/overview").json()["runs"][0]["status"] == "unavailable"


def test_directory_citations_and_dissent(tmp_path, monkeypatch, private_client):
    from test_committee import offline_run

    from aegis.ops.claims import Rebuttal
    from aegis.ops.model import Policy

    def contradiction(role, context, answer):
        if isinstance(answer, Rebuttal):
            return answer.model_copy(update={"disagrees_with": ["analysis", "plan"]})
        if role == "Fundamentals" and hasattr(answer, "citation"):
            return answer.model_copy(
                update={"citation": answer.citation.model_copy(update={"value": 999.0})}
            )
        return answer

    db, trace = offline_run(
        tmp_path,
        monkeypatch,
        scenario=contradiction,
        policy=Policy(role_models={"Challenge": "independent-test"}),
    )
    path = "/api/runs/" + trace["id"]
    with private_client(db) as client:
        data = client.get(path + "/inspection").json()
        run = data["summary"]
        assert run["offline"] and run["status"] == "blocked" and run["reconciled"]
        assert data["evaluation"]["tool_calls"] == 10
        assert data["run"] == trace
        assert len(trace["artifact"]["research"]["disagreements"]) == 2
        tasks = {t["stage"]: t for t in run["tasks"]}
        assert tasks["challenge"]["requested_models"] == ["independent-test"]
        assert tasks["analysis"]["flags"] and not tasks["analysis"]["citation_matches"]
        assert tasks["challenge"]["citation_matches"]
        assert data["tool_checks"][str(tasks["challenge"]["tool_event"])]
        assert (
            tasks["revision"]["tool_value"]
            == trace["artifact"]["research"]["revision"]["added"]
        )
        assert run["input"] + run["output"] == 2 * len(trace["usage"])
        assert client.get(path + "/report").text.startswith("OFFLINE DEMONSTRATION")
        assert client.get(path + "/trace").json()["artifact"] == trace["artifact"]
        with db.transaction() as con:
            con.execute(
                "UPDATE events SET detail=json_set(detail,'$.value',json('{}')) WHERE type='tool_result'"
            )
        data = client.get(path + "/inspection").json()
        assert not data["summary"]["reconciled"]
        assert not any(data["tool_checks"].values())
        assert client.get(path + "/report").status_code == 409


def test_mock_and_approved_history(tmp_path, monkeypatch, private_client):
    from test_committee import offline_run

    db, trace = offline_run(tmp_path, monkeypatch)
    queued = db.submit({"symbol": "TEST"}, "daily", "mock", "offline-test", 0)
    with private_client(db) as client:
        snap = client.get("/api/overview").json()["runs"]
        assert all(r["offline"] for r in snap)
        assert {r["status"] for r in snap} == {"demo", "queued"}
        assert client.get(f"/api/runs/{queued}/inspection").json()["evaluation"] is None
        db.approve(trace["id"], trace["artifact_hash"], "test-reviewer")
        run = client.get("/api/overview").json()["runs"][-1]
        assert (
            run["status"] == "reviewed"
            and run["review"]["sha256"] == trace["artifact_hash"]
        )
        with db.transaction() as con:
            con.execute("UPDATE runs SET review='{}' WHERE state='reviewed'")
        run = client.get("/api/overview").json()["runs"][-1]
        assert run["status"] == "blocked" and not run["review"]
        assert client.get(f"/api/runs/{trace['id']}/report").status_code == 409


def test_overview_no_false_eligibility_or_lease_secret(tmp_path, private_client):
    db = Store(tmp_path / "private.db")
    run = db.submit({"symbol": "TEST"}, "weekly", "local", "test", 0)
    task = db.claim("local", "test", 1)
    db.reserve(task, 0, 0)
    db.finish(task, {}, artifact={"vetoes": []})
    with private_client(db) as client:
        snap = client.get("/api/overview")
        item = snap.json()["runs"][0]
        assert item["status"] == "blocked" and not item["reconciled"]
        assert item["reserved_tokens"] is None
        assert task["token"] not in snap.text
        assert "Unsettled model usage" in item["issues"]
        assert client.get(f"/api/runs/{run}/report").status_code == 409
        assert client.get("/api/runs/absent/inspection").status_code == 404
