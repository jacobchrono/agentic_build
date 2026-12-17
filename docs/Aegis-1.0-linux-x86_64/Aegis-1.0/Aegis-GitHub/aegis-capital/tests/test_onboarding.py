"""Local-only onboarding evaluation. No network or index membership claims."""

import argparse
import csv
import json
import secrets
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pandas as pd
import pytest

from aegis.ops import coverage, onboarding, roster
from aegis.ops.evidence import SNAPSHOT, packet
from aegis.providers import MEMBERSHIP, fixtures
from aegis.public_data import FLOWS, STOCKS
from aegis.public_sources import ISSUERS


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AEGIS_STATE", str(tmp_path / "data"))
    monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
    monkeypatch.setattr(
        coverage, "request", lambda _: pytest.fail("Unexpected network")
    )
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda *_: pytest.fail("Live quote")
    )


def member(ticker="TEST", **updates):
    return {
        "security": ticker,
        "issuer": ticker,
        "ticker": ticker,
        "name": "Synthetic",
        "index_id": "SP500",
        "effective": "2020-01-01",
        "until": "",
        "available_at": "2020-01-01T10:00:00Z",
        "provider": "fixture",
        "confidence": "1",
        "cik": "",
        "sector": "Synthetic sector",
        "industry": "",
        **updates,
    }


def write(rows):
    with Path("list.csv").open("w", newline="") as handle:
        out = csv.DictWriter(handle, fieldnames=[*MEMBERSHIP, *sorted(roster.EXTRA)])
        out.writeheader()
        out.writerows(rows)


def cli(*args):
    parser = argparse.ArgumentParser()
    onboarding.configure(parser)
    return onboarding.execute(parser.parse_args(args))


IMPORT = ("--import-roster", "list.csv", "--authorized", "--as-of", "2025-01-01")


def test_versions_overlap_and_dry_run():
    rows = [
        member("OLD", security="A", issuer="CO", until="2024-01-01", name="Old name"),
        member(
            "NEW",
            security="A",
            issuer="CO",
            effective="2024-01-01",
            action="ticker_change",
            action_date="2024-01-01",
        ),
        member("GONE", until="2024-01-01", action="delisted", action_date="2024-01-01"),
        member("LATE", available_at="2025-01-02T00:00:00Z"),
        member("OTHER"),
        member("OTHER"),
        member("../ESCAPE"),
    ]
    write(rows)
    with pytest.raises(PermissionError):
        cli("--import-roster", "list.csv", "--as-of", "2025-01-01")
    preview = cli(*IMPORT, "--dry-run")
    assert not Path("data").exists()
    assert preview["union"]["quarantined_rows"] == 3
    key = cli(*IMPORT)["snapshot"]
    assert cli(*IMPORT)["snapshot"] == key
    before = sorted(Path("data").rglob("*"))
    assert cli("--refresh", key, "--online", "--dry-run")["candidates"] == ["NEW"]
    assert sorted(Path("data").rglob("*")) == before
    older = cli(*IMPORT[:-1], "2023-01-01")["snapshot"]
    assert older != key
    assert cli("--refresh", older, "--dry-run")["candidates"] == ["GONE", "OLD"]
    assert cli("--report", key)["union"]["inactive_rows"] == 3
    with pytest.raises(ValueError):
        cli("--refresh", "../bad")
    with pytest.raises(PermissionError):
        cli("--refresh", key, "--quotes", "--online")


def test_public_preserved_and_authorized_market():
    before = SNAPSHOT.read_bytes()
    assert len(json.loads(before)["issuers"]) == len(ISSUERS) == 56
    write(
        [member(t, security="SIM1" if t == "IBM" else t) for t in ISSUERS]
        + [member("IBM", security="SIM1", index_id="DJIA"), member("UNKNOWN")]
    )
    key = cli(*IMPORT)["snapshot"]
    fixtures()["fact_price_daily"].to_parquet("local.parquet")
    result = cli("--refresh", key, "--market", "local.parquet", "--authorized")
    assert result["union"]["processed_companies"] == 56
    assert result["union"]["with_market_data"] == 1
    assert result["indexes"]["DJIA"]["processed_securities"] == 1
    assert result["union"]["exclusions"] == {"SEC capture unavailable offline": 1}
    rows = json.loads(Path(result["registry"]).read_bytes())["rows"]
    assert all(r["public_eligible"] and r["quarterly"] for r in rows[:-1])
    assert rows[-2]["market"]["authorized_daily"]["sessions"] > 100
    assert SNAPSHOT.read_bytes() == before and not coverage.available()


def filings(cik, tickers, broken=False):
    """Six fiscal years of synthetic SEC submissions, point facts and YTD flows."""
    recent = {
        k: []
        for k in (
            "form",
            "accessionNumber",
            "filingDate",
            "reportDate",
            "acceptanceDateTime",
        )
    }
    sub = {
        "cik": cik,
        "tickers": tickers,
        "sicDescription": "Synthetic industry",
        "filings": {"recent": recent},
    }
    gaap = {}
    cutoff = datetime.now(UTC).date()
    for year in range(cutoff.year - 6, cutoff.year + 1):
        for i, end in enumerate(("03-31", "06-30", "09-30", "12-31"), 1):
            period = f"{year}-{end}"
            if period > str(cutoff):
                continue
            acc = f"{cik}-{year % 100:02}-{i:06}"
            form = "10-K" if i == 4 else "10-Q"
            for k, v in zip(
                recent, [form, acc, period, period, period + "T00:00:00Z"], strict=True
            ):
                recent[k].append(v)
            for key, n in {
                "assets": 1e8,
                "liabilities": 4e7,
                "equity": 4e7 if broken else 6e7,
                "sales": 1e7 * i,
                "profit": 1e6 * i,
            }.items():
                tag = (STOCKS | FLOWS)[key]
                item = {
                    "fp": "FY" if i == 4 else f"Q{i}",
                    "accn": acc,
                    "form": form,
                    "filed": period,
                    "end": period,
                    "val": n,
                }
                if key in FLOWS:
                    item["start"] = f"{year}-01-01"
                gaap.setdefault(tag, {"units": {"USD": []}})["units"]["USD"].append(
                    item
                )
    return sub, {"cik": int(cik), "facts": {"us-gaap": gaap}}


def mock_sec(monkeypatch, interrupt=False):
    listing = {
        "fields": ["cik", "name", "ticker", "exchange"],
        "data": [
            [42, "Synthetic", "TEST", "NYSE"],
            [42, "Synthetic", "TEST-B", "NYSE"],
            [43, "Broken", "BROKEN", "Nasdaq"],
        ],
    }
    payloads = {coverage.LISTING: listing}
    for cik, tickers in [
        ("0000000042", ["TEST", "TEST-B"]),
        ("0000000043", ["BROKEN"]),
    ]:
        payloads.update(
            zip(
                coverage.urls(tickers[0], cik).values(),
                filings(cik, tickers, cik.endswith("43")),
                strict=True,
            )
        )
    calls = []

    def request(url):
        calls.append(url)
        if interrupt and len(calls) == 4:
            raise KeyboardInterrupt
        return json.dumps(payloads[url]).encode()

    monkeypatch.setattr(coverage, "request", request)
    return calls


def test_resume_share_classes_and_quarantine(monkeypatch):
    write(
        [
            member(cik="42"),
            member("TEST-B", issuer="TEST"),
            member("BROKEN"),
            member("UNLISTED"),
        ]
    )
    key = cli(*IMPORT)["snapshot"]
    calls = mock_sec(monkeypatch, True)
    with pytest.raises(KeyboardInterrupt):
        cli("--refresh", key, "--online", "--workers", "1")
    assert len(calls) == 4
    assert not coverage.available()
    assert cli("--refresh", key, "--online", "--dry-run")["checkpoints"] == [
        "TEST",
        "TEST-B",
    ]
    calls = mock_sec(monkeypatch)
    result = cli("--refresh", key, "--online")
    assert len(calls) == 2 and all("0000000043" in url for url in calls)
    assert result["union"]["processed_companies"] == 1
    assert result["union"]["processed_securities"] == 2
    assert result["union"]["quarantined_rows"] == 2
    assert coverage.available() == {"TEST", "TEST-B"}
    assert packet("TEST-B")["experimental"]
    rows = json.loads(Path(result["registry"]).read_bytes())["rows"]
    assert rows[0]["cik"] == rows[1]["cik"] == "0000000042"
    assert (
        rows[0]["industry"] == "Synthetic industry" and not rows[0]["public_eligible"]
    )
    assert "balance mismatch" in rows[2]["reason"]
    rejected = json.loads(
        (onboarding.directory() / "quarantine" / f"{key}.json").read_bytes()
    )
    assert len(rejected) == 2
    assert cli("--report", key)["union"] == result["union"]
    cli("--refresh", key, "--online")
    assert len(calls) == 2
    next(
        onboarding.directory().glob("captures/*/0000000042-facts.json.gz")
    ).write_bytes(b"corrupt")
    assert cli("--refresh", key)["union"]["processed_companies"] == 0
    assert not coverage.available()


def test_quote_new_mapping_without_expanding_pages(monkeypatch):
    monkeypatch.setattr(
        "aegis.finnhub.require_network", lambda: None
    )  # MockTransport only
    from aegis import finnhub

    mock_sec(monkeypatch)
    write([member()])
    key = cli(*IMPORT)["snapshot"]
    now = pd.Timestamp("2025-03-28T22:00Z")
    monkeypatch.setattr(finnhub, "now", lambda: now)
    monkeypatch.setenv("FINNHUB_API_KEY", secrets.token_hex())
    client = httpx.Client
    calls = []

    def reply(request):
        calls.append(request.url)
        return httpx.Response(
            200,
            json={
                "t": int(now.timestamp()) - 7200,
                "c": 20,
                "pc": 19,
                "h": 21,
                "l": 18,
                "o": 19,
            },
        )

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(reply), **kw)
    )
    args = ["--refresh", key, "--online", "--quotes", "--authorized"]
    assert cli(*args)["union"]["with_market_data"] == 1
    assert cli(*args)["union"]["with_market_data"] == 1 and len(calls) == 1
    assert calls[0].params["symbol"] == "TEST" and "TEST" not in ISSUERS


def test_hundreds_offline_and_tamper(tmp_path):
    write([member(f"FI{i:04d}") for i in range(550)])
    key = cli(*IMPORT)["snapshot"]
    result = cli("--refresh", key, "--workers", "4")
    assert result["union"]["eligible_companies"] == 550
    assert result["union"]["processed_companies"] == 0
    assert result["union"]["excluded_rows"] == 550
    path = onboarding.directory() / "rosters" / f"{key}.json"
    path.write_bytes(path.read_bytes().replace(b"FI0000", b"BAD000"))
    with pytest.raises(ValueError, match="checksum"):
        cli("--refresh", key, "--online")


def test_incremental_new_class_and_cik_disagreement(monkeypatch):
    calls = mock_sec(monkeypatch)
    write([member()])
    old = cli(*IMPORT)["snapshot"]
    cli("--refresh", old, "--online")
    assert len(calls) == 3
    write([member(), member("TEST-B", issuer="TEST"), member("BROKEN", cik="99")])
    new = cli(*IMPORT)["snapshot"]
    result = cli("--refresh", new, "--online")
    assert old != new and len(calls) == 3
    assert result["union"]["processed_securities"] == 2
    assert result["union"]["exclusions"] == {"CIK mismatch": 1}
    assert cli("--report", old)["union"]["processed_securities"] == 1
    assert coverage.available() == {"TEST", "TEST-B"}


def test_quotes_denied_without_losing_statements(monkeypatch):
    mock_sec(monkeypatch)
    write([member()])
    key = cli(*IMPORT)["snapshot"]
    result = cli("--refresh", key, "--online", "--quotes", "--authorized")
    assert result["union"]["processed_securities"] == 1
    assert result["union"]["missing_by_security"]["market"] == 1
    assert result["union"]["market_errors"]


def test_no_pages_state(monkeypatch):
    monkeypatch.setenv("AEGIS_STATE", "docs/private")
    write([member()])
    with pytest.raises(ValueError, match="Private"):
        cli(*IMPORT)
    assert not Path("docs").exists()
