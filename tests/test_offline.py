"""Offline Stable boundaries. Never fetch a policy, a feed or a provider response."""

import json
import secrets
import socket
from datetime import UTC, datetime
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError

import httpx
import pytest
from fastapi.testclient import TestClient
from test_committee import offline_run

from aegis import network, robots
from aegis.daily import PriceError, fetch_daily
from aegis.finnhub import FeedError, Finnhub
from aegis.ops.inventory import coverage
from aegis.ops.maintenance import status
from aegis.ops.recovery import recover, save
from aegis.ops.store import Store
from aegis.ops.web import application
from aegis.public_sources import request
from aegis.reader import read_feeds


def test_socket_and_provider_barriers():
    assert network.OFFLINE
    before = network.BLOCKED
    with pytest.raises(PermissionError):
        socket.getaddrinfo("invalid.example", 443)
    with socket.socket() as conn, pytest.raises(PermissionError):
        conn.connect(("192.0.2.1", 443))
    with socket.socket(type=socket.SOCK_DGRAM) as udp, pytest.raises(PermissionError):
        udp.sendto(b"test", ("192.0.2.1", 53))
    assert network.BLOCKED - before == 3
    with socket.socket() as conn:
        conn.bind(("127.0.0.1", 0))
    with pytest.raises(PermissionError):
        request("https://www.sec.gov/files/company_tickers_exchange.json")
    with pytest.raises(PriceError, match="disabled offline"):
        fetch_daily("IBM", "demo")
    with pytest.raises(PermissionError):
        read_feeds(["IBM"], datetime.now(UTC))
    with (
        httpx.Client(trust_env=False) as client,
        pytest.raises(FeedError, match="disabled"),
    ):
        Finnhub(client).fetch("quote", "IBM", {})
    assert network.BLOCKED == before + 3


def test_robots_matching():
    google = "User-agent: *\nDisallow: /\nAllow: /$\nAllow: /?\nAllow: /home/"
    assert not robots.allowed(google, "AegisPersonalRSS", "/rss/search?q=IBM")
    assert robots.allowed(google, "AegisPersonalRSS", "/?p=1")
    policy = """User-agent: *
Disallow: /
User-agent: Aegis
Disallow: /private
Allow: /private/info$
Disallow: /path/*/hidden
Disallow: /in%c3%a9dit
User-agent: AEGIS
Disallow: /merge
Allow: /merge/ok
Disallow: /merge/ok"""
    for path in (
        "/%70rivate",
        "/private/info?a",
        "/path/x/hidden",
        "/inédit",
        "/merge",
    ):
        assert not robots.allowed(policy, "aegis", path)
    for path in ("/private/info", "/public", "/merge/ok"):
        assert robots.allowed(policy, "aegis", path)
    assert not robots.allowed(policy, "Other", "/public")


@pytest.mark.parametrize("code", [301, 302, 401, 403, 404, 410, 429, 503])
def test_robots_errors(monkeypatch, code):
    monkeypatch.setattr(robots, "_cache", {})
    url = "https://data.sec.gov/submissions/CIK0000051143.json"

    def fetch(req, timeout):
        assert req.full_url == "https://data.sec.gov/robots.txt"
        raise HTTPError(req.full_url, code, "policy", {}, None)

    with pytest.raises(PermissionError):
        robots.check(url, "Aegis", fetch=fetch)
    if code in (404, 410):
        robots.check(url, "Aegis", official_api=True, fetch=fetch)
    else:
        with pytest.raises(PermissionError):
            robots.check(url, "Aegis", official_api=True, fetch=fetch)
    assert robots.RejectRedirect().redirect_request() is None


def test_robots_cache_expiry(monkeypatch):
    monkeypatch.setattr(robots, "_cache", {})
    calls = []
    clock = [0]
    monkeypatch.setattr(robots.time, "monotonic", lambda: clock[0])

    def fetch(req, timeout):
        calls.append(req.full_url)
        response = BytesIO(b"User-agent: *\nDisallow: /restricted")
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "text/plain"
        return response

    robots.check("https://www.sec.gov/files/test", "Aegis", fetch=fetch)
    with pytest.raises(PermissionError):
        robots.check("https://www.sec.gov/restricted", "Aegis", fetch=fetch)
    assert len(calls) == 1
    clock[0] += 86401
    robots.check("https://www.sec.gov/files/test", "Aegis", fetch=fetch)
    assert len(calls) == 2


def test_offline_financial_routes(tmp_path, monkeypatch):
    secret = secrets.token_hex()
    monkeypatch.setenv("AEGIS_OPS_TOKEN", secret)
    db = Store(tmp_path / "operations.sqlite")
    with TestClient(application(db)) as client:
        for url in (
            "/market/",
            "/market/app.js",
            "/library",
            "/draft",
            "/api/coverage",
        ):
            assert client.get(url).status_code == 401
        client.auth = ("operator", secret)
        for name in ("quote.js", "quote.html", "operations.sqlite", ".env"):
            assert client.get("/market/" + name).status_code == 404
        assert "unavailable offline" in client.get("/market/app.js").text
        assert client.get("/market/").headers["x-dns-prefetch-control"] == "off"
        assert "ttm_capex" in client.get("/library?symbol=AAPL").text
        assert client.get("/library?saved=../operations.sqlite").status_code == 404
        assert client.get("/library?symbol=invalid").status_code == 404
        assert "Private draft" in client.get("/draft").text
        data = client.get("/api/coverage").json()
        assert data == coverage(tmp_path)
        assert [
            data[x]
            for x in (
                "issuer_count",
                "quarters",
                "annual_records",
                "with_market_prices",
            )
        ] == [56, 1120, 336, 0]


def test_private_tree_roundtrip(tmp_path, monkeypatch):
    home = tmp_path / "home"
    data = home / "data"
    data.mkdir(parents=True)
    db, trace = offline_run(data, monkeypatch)
    db.approve(trace["id"], trace["artifact_hash"], "fixture")
    db.path.rename(data / "operations.sqlite")
    db = Store(data / "operations.sqlite")
    monkeypatch.delenv("AEGIS_GGUF", raising=False)
    for key in (
        "data/valuations/demo.json",
        "inputs/prices.csv",
        "data/expanded/index.json",
        "outputs/test.docx",
        "data/quarantine/bad",
        "models/demo.gguf",
    ):
        path = home / key
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(b"example fixture")
    (home / ".env").write_text("exclude")
    target = tmp_path / "backup"
    with pytest.raises(PermissionError):
        save(home, target)
    receipt = save(home, target, authorized=True)
    assert receipt["additional_files"] == 5
    assert not list(target.rglob(".env")) and not list(target.rglob("*.gguf"))
    assert len(json.loads((target / "inventory.json").read_bytes())["models"]) == 1
    result = recover(target, tmp_path / "restored")
    assert result["models_to_verify"] == 1
    restored = Store(tmp_path / "restored/data/operations.sqlite")
    assert db.detail(trace["id"]) == restored.detail(trace["id"])
    assert all(status(restored)["paused"].values())
    with pytest.raises(ValueError):
        recover(target, home)
    (target / "content/inputs/prices.csv").write_bytes(b"altered")
    with pytest.raises(ValueError):
        recover(target, tmp_path / "corrupt")
    assert not (tmp_path / "corrupt").exists()


def test_backup_rejects_linked_input(tmp_path, private_link):
    home = tmp_path / "home"
    (home / "inputs").mkdir(parents=True)
    (home / "data").mkdir()
    (home / ".env").write_text("exclude")
    private_link(home / "inputs/linked", home / ".env")
    with pytest.raises(ValueError):
        save(home, tmp_path / "unsafe", authorized=True)
