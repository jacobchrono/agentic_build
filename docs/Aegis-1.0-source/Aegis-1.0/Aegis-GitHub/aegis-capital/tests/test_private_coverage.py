"""Synthetic fixtures for private, read-only universe expansion."""

import gzip
from datetime import UTC, datetime

import pytest

from aegis.ops import coverage
from aegis.ops.evidence import packet, valuation, vetoes


def test_roster_and_listing(tmp_path):
    roster = tmp_path / "test.csv"
    roster.write_text("symbol\nTEST\nTEST-B\n")
    assert coverage.symbols(roster) == ["TEST", "TEST-B"]
    for invalid in ("../TEST", "TEST\nTEST", "https://test.invalid"):
        roster.write_text("symbol\n" + invalid + "\n")
        with pytest.raises(ValueError):
            coverage.symbols(roster)
    listing = {
        "fields": ["cik", "name", "ticker", "exchange"],
        "data": [[42, "Synthetic", "TEST", "NYSE"]],
    }
    assert coverage.mapping("TEST", listing) == "0000000042"
    listing["data"] *= 2
    with pytest.raises(ValueError):
        coverage.mapping("TEST", listing)


def test_capture_integrity(tmp_path, monkeypatch):
    monkeypatch.setattr(coverage, "request", lambda url: b'{"synthetic": true}')
    url = coverage.LISTING
    test = coverage.read(tmp_path, "listing", url, True)
    assert coverage.read(tmp_path, "listing", url) == test
    with pytest.raises(ValueError):
        coverage.read(tmp_path, "listing", "https://test.invalid")
    (tmp_path / "listing.json.gz").write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError):
        coverage.read(tmp_path, "listing", url)


def test_issuer_mismatch_and_private_veto():
    with pytest.raises(ValueError, match="mapping"):
        coverage.normalize(
            "TEST",
            "0000000042",
            {"tickers": ["TEST"], "cik": "0000000043"},
            {},
            datetime.now(UTC),
        )
    p = packet("IBM")
    p.update(
        experimental=True,
        shares={"value": 100, "date": "2026-11-01"},
        price={"close": 10, "date": "2026-12-11", "drawdown_pct": -5},
        ttm={"fcf": 70},
    )
    assert not valuation(p)["available"]
    assert "Private coverage pending issuer review" in vetoes(p)
