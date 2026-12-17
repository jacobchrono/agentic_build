"""Offline mock transport. Never read a developer credential or use live data."""

import secrets
import sys

import duckdb
import httpx
import pandas as pd
import pytest

from aegis import cli
from aegis import finnhub as fh
from aegis.providers import fixtures, load_local

FRIDAY = pd.Timestamp("2025-03-28T22:00Z")
MONDAY = pd.Timestamp("2025-03-31T22:00Z")


@pytest.fixture
def mock(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "aegis.finnhub.require_network", lambda: None
    )  # MockTransport only
    monkeypatch.chdir(tmp_path)
    key = secrets.token_hex()
    monkeypatch.setenv("FINNHUB_API_KEY", key)
    requests, responses, sleeps = [], [], []
    monkeypatch.setattr(fh, "now", lambda: FRIDAY)
    monkeypatch.setattr(fh.time, "sleep", sleeps.append)

    def handle(request):
        assert request.url.host == "finnhub.io" and request.url.scheme == "https"
        assert request.headers["X-Finnhub-Token"] == key and key not in str(request.url)
        requests.append(request.url)
        return responses.pop(0)

    client = httpx.Client
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs),
    )
    return requests, responses, sleeps, key


def daily(days):
    rows = fixtures()["fact_price_daily"]
    rows = rows[
        (rows.security == "SIM1") & rows.session.isin(pd.to_datetime(days, utc=True))
    ]
    return {
        "s": "ok",
        "t": [int(day.timestamp()) for day in rows.session],
        **{
            k: rows[col].tolist()
            for k, col in zip("ohlcv", ["open", "high", "low", "close", "volume"])
        },
    }


def quote():
    return {
        "c": 100,
        "o": 99,
        "h": 101,
        "l": 98,
        "pc": 98,
        "t": int(FRIDAY.timestamp()) - 7200,
    }


def test_incremental(mock, tmp_path, monkeypatch, capsys):
    calls, replies, _, _ = mock
    args = ["IBM", "--data", "daily", "--authorize-candles", "--since", "2025-03-27"]
    replies.append(httpx.Response(200, json=daily(["2025-03-27", "2025-03-28"])))
    assert fh.main(args + ["--online"]) == 0
    assert fh.main(args + ["--online"]) == 0 and len(calls) == 1
    monkeypatch.setattr(fh, "now", lambda: MONDAY)
    assert fh.main(args + ["--dry-run"]) == 0 and len(calls) == 1
    assert str(int(MONDAY.normalize().timestamp())) in capsys.readouterr().out
    replies.append(httpx.Response(200, json=daily(["2025-03-31"])))
    assert fh.main(args + ["--online"]) == 0
    assert int(calls[-1].params["from"]) == MONDAY.normalize().timestamp()
    with duckdb.connect("data/catalog.duckdb", read_only=True) as db:
        frame = db.execute("select * from finnhub_daily order by session").df()
        assert len(frame) == 3 and frame.session.is_unique
        assert set(frame.provider) == {"Finnhub"} and set(frame.security) == {"IBM"}
        assert frame.source_at.notna().all() and frame.retrieved_at.equals(
            frame.available_at
        )
        assert set(frame.quality) == {"validated"} and frame.snapshot.nunique() == 2
        assert (
            "fact_financial_normalized"
            not in db.execute("show tables").df().name.values
        )
    paths = list(tmp_path.glob("data/silver/*/finnhub_daily.parquet"))
    assert sum(len(load_local(p, "Market", authorized=True)) for p in paths) == 3
    assert len(list(tmp_path.glob("data/bronze/*.gz"))) == 2


def test_cached_snapshots_and_repeated_event(
    mock, monkeypatch, tmp_path, capsys, caplog
):
    calls, replies, sleeps, key = mock
    profile = {
        "ticker": "IBM",
        "name": "Fixture",
        "exchange": "NYSE",
        "currency": "USD",
        "marketCapitalization": 100,
        "shareOutstanding": 10,
    }
    metrics = {"symbol": "IBM", "metric": {"52WeekHigh": 110, "52WeekLow": 80}}
    replies.extend(
        httpx.Response(200, json=r) for r in [quote(), profile, metrics, quote()]
    )
    args = ["IBM", "--online", "--data", "quote", "profile", "metrics"]
    assert fh.main(args) == 0
    assert fh.main(args) == 0 and len(calls) == 3 and len(sleeps) >= 2
    monkeypatch.setattr(fh, "now", lambda: FRIDAY + pd.Timedelta(minutes=6))
    assert fh.main(args) == 0 and len(calls) == 4
    with duckdb.connect("data/catalog.duckdb", read_only=True) as db:
        assert db.execute("select count(*) from finnhub_quote").fetchone() == (1,)
        assert db.execute(
            "select source_at,quality from finnhub_profile"
        ).fetchone() == (None, "source_time_unknown")
        assert db.execute("select high_52w from finnhub_metrics").fetchone() == (110,)
    assert key not in capsys.readouterr().out + caplog.text
    assert not any(
        key.encode() in p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
    )


@pytest.mark.parametrize(
    "status,count,reason",
    [
        (401, 1, "authentication"),
        (403, 1, "access denied"),
        (429, 2, "rate limited"),
        (503, 2, "unavailable"),
        (302, 1, "rejected"),
        (200, 1, "unsafe"),
    ],
)
def test_safe_errors(mock, status, count, reason, capsys, caplog):
    calls, replies, sleeps, key = mock
    replies.extend(
        httpx.Response(
            status,
            json={"name": key},
            headers={"Retry-After": "4", "Location": "https://example.org"},
        )
        for _ in range(count)
    )
    assert fh.main(["IBM", "AAPL", "--online"]) == 1
    assert len(calls) == count
    if count == 2:
        assert sleeps[0] == 4
    output = capsys.readouterr()
    assert reason in output.out and key not in output.out + output.err + caplog.text


def test_transient_recovery(mock):
    calls, replies, _, _ = mock
    replies.extend([httpx.Response(429), httpx.Response(200, json=quote())])
    assert fh.main(["IBM", "--online"]) == 0 and len(calls) == 2


@pytest.mark.parametrize(
    "bad,reason",
    [
        ({}, "missing"),
        ({"s": "no_data"}, "missing"),
        (dict(quote(), c=-1), "invalid"),
        (dict(quote(), t=1), "stale"),
        (dict(quote(), symbol="MSFT"), "mismatch"),
    ],
)
def test_bad_quote(mock, bad, reason, capsys, tmp_path):
    mock[1].append(httpx.Response(200, json=bad))
    assert fh.main(["IBM", "--online"]) == 1
    assert reason in capsys.readouterr().out and not (tmp_path / "data/silver").exists()


@pytest.mark.parametrize(
    "days,reason",
    [
        (["2025-03-28"], "missing"),
        (["2025-03-27"], "stale"),
        (["2025-03-27", "2025-03-28"], "duplicate"),
    ],
)
def test_bad_candles(mock, days, reason, tmp_path, capsys):
    data = daily(days)
    if reason == "duplicate":
        data["t"][1] = data["t"][0]
    mock[1].append(httpx.Response(200, json=data))
    assert (
        fh.main(
            [
                "IBM",
                "--online",
                "--data",
                "daily",
                "--since",
                "2025-03-27",
                "--authorize-candles",
            ]
        )
        == 1
    )
    assert reason in capsys.readouterr().out and not (tmp_path / "data/silver").exists()


def test_cli_gates(mock, monkeypatch, tmp_path):
    monkeypatch.delenv("FINNHUB_API_KEY")
    monkeypatch.setattr(sys, "argv", ["aegis", "finnhub", "ibm", "AAPL", "--dry-run"])
    assert cli.main() == 0 and not (tmp_path / "data").exists()
    for args in [["UNKNOWN"], ["IBM", "IBM"], ["IBM", "--data", "daily"]]:
        with pytest.raises(SystemExit):
            fh.main([*args, "--online"])
    assert fh.main(["IBM", "--online"]) == 1
    pages = tmp_path / "docs"
    pages.mkdir()
    monkeypatch.chdir(pages)
    with pytest.raises(SystemExit):
        fh.main(["IBM", "--online"])
    assert not mock[0] and not list(pages.iterdir())
