import json
from pathlib import Path

import pytest

from aegis.company import DOMAINS, trailing
from aegis.public_data import ACCESSION
from aegis.public_sources import ISSUERS


def test_profiles_and_reports():
    snapshot = json.loads(
        (Path(__file__).resolve().parents[3] / "docs/snapshot.json").read_text()
    )
    assert set(DOMAINS) == set(ISSUERS)
    for c in snapshot["issuers"]:
        p = c["profile"]
        assert p["website"] == f"https://{DOMAINS[c['symbol']]}/"
        assert p["sic"].isdigit() and p["industry"] and p["location"]
        assert 0 < len(p["reports"]) <= 8
        for report in p["reports"]:
            assert ACCESSION.fullmatch(report["id"])
            assert report["accepted"] <= snapshot["asOf"]
            assert report["form"] in ("8-K", "8-K/A")
        if c["ttm"]:
            assert c["ttm"]["sales"] == sum(q["sales"] for q in c["quarterly"][-4:])
            if c["quarterly"][-1]["label"] == "Q4":
                assert c["ttm"]["sales"] == pytest.approx(
                    c["annual"][-1]["sales"], abs=1e6
                )


def test_synthetic_trailing_totals():
    quarters = [
        {
            "end": f"{y}-{end}",
            "label": f"Q{i}",
            "sales": 10 * (y - 2022),
            "profit": 2,
            "assets": 80 if y == 2023 else 120,
        }
        for y in [2023, 2024]
        for i, end in enumerate(["03-31", "06-30", "09-30", "12-31"], 1)
    ]
    assert trailing(quarters) == {
        "sales": 80,
        "profit": 8,
        "profitMargin": 10,
        "salesGrowth": 100,
        "marginChange": -10,
        "roa": 8,
    }
    assert not trailing(quarters, lag=True)
    quarters[-2]["amended"] = True
    assert not trailing(quarters)
    quarters[-2]["amended"] = False
    quarters[-3]["label"] = "Q1"
    assert not trailing(quarters)


def test_shares_ignore_ambiguous_or_late_cover_counts():
    from aegis.company import cover_shares

    q = {
        "end": "2026-01-01",
        "id": "fake",
        "amended": False,
        "filed": "2026-02-01",
        "form": "10-Q",
    }
    record = {
        "accn": "fake",
        "form": "10-Q",
        "end": "2026-01-17",
        "filed": "2026-02-01",
        "val": 10,
    }
    rows = [record]
    facts = {"dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": rows}}}}
    assert cover_shares(facts, q) == {"value": 10, "date": "2026-01-17", "id": "fake"}
    rows.append(record)
    assert not cover_shares(facts, q)
    rows.pop()
    record["end"] = "2026-02-02"
    assert not cover_shares(facts, q)
