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
