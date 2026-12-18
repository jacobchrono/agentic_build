"""Read-only coverage and a disposable exercise of the local operator path."""

import json
import secrets
import sys

import pytest
from fastapi.testclient import TestClient

from aegis import offline
from aegis.ops.evidence import packet, vetoes
from aegis.ops.store import Store, SWITCHES
from aegis.ops.web import application
from aegis.paths import SNAPSHOT


def test_cached_period():
    snapshot = json.loads(SNAPSHOT.read_bytes())
    p = packet("PFE")
    assert len(p["quarters"]) >= 4
    if snapshot["asOf"] == "2026-12-13T21:53:34.305646+00:00":
        row = next(c for c in snapshot["issuers"] if c["symbol"] == "PFE")
        assert row["cik"] == "0000078003"
        assert row["quarterly"][-1]["id"] == "0000078003-26-000127"
        for key, expected in {"sales": 63625000000, "profit": 4033000000,
                              "fcf": 11786000000}.items():
            assert sum(q[key] for q in row["quarterly"][-4:]) == p["ttm"][key] == expected
        assert p["ttm"]["profitMargin"] == 6.3387
        assert p["ttm"]["salesGrowth"] == 1.3379
        assert p["ttm"]["marginChange"] == -9.31472
    assert vetoes({**p, "experimental": True})


def test_local_roundtrip(tmp_path, monkeypatch, capsys):
    home = tmp_path / "original"
    monkeypatch.setenv("AEGIS_HOME", str(home))
    monkeypatch.delenv("AEGIS_STATE", raising=False)
    monkeypatch.delenv("AEGIS_GGUF", raising=False)

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["offline", *map(str, args)])
        offline.main()
        return capsys.readouterr().out.strip()

    assert json.loads(run("inventory"))["issuer_count"] > 0
    assert not home.exists()
    assert json.loads(run("doctor"))["sqlite"] == "ok"
    run("value", "PFE")
    run("research")
    db = Store(home / "data/operations.sqlite")
    token = secrets.token_hex(32)
    monkeypatch.setenv("AEGIS_OPS_TOKEN", token)
    with TestClient(application(db)) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/library").status_code == 401
        client.auth = ("operator", token)
        for url in ["/", "/library", "/market/", "/draft", "/market/snapshot.json"]:
            assert client.get(url).status_code == 200
        assert client.get("/market/quote.js").status_code == 404
    backup = tmp_path / "backup"
    new = tmp_path / "recovered"
    run("backup", backup, "--authorized")
    run("restore", backup, new)
    restored = Store(new / "data/operations.sqlite")
    assert all(restored.paused(s) for s in SWITCHES)
    for pattern in ("reports/*.html", "valuations/*.json"):
        artifact, = (home / "data").glob(pattern)
        assert artifact.read_bytes() == (new / artifact.relative_to(home)).read_bytes()
    with pytest.raises(SystemExit) as exc:
        run("restore", backup, new)
    assert exc.value.code == 2
