"""Private temporary databases, no data providers."""

import json
import shutil
from copy import deepcopy
from datetime import date
from hashlib import sha256

import duckdb
import pytest

from aegis.data_cli import output, plan, run
from aegis.financial import (
    fresh,
    ingest,
    inspect_capture,
    lineage,
    migrate,
    problems,
    review,
    select_capture,
    statement_inputs,
)
from aegis.ops.evidence import evidence_tools, packet
from aegis.paths import SNAPSHOT
from aegis.valuation import statements

ASOF = "2026-12-13T21:53:34.305646+00:00"


@pytest.fixture
def extract():
    data = json.loads(SNAPSHOT.read_bytes())
    data["issuers"] = [c for c in data["issuers"] if c["symbol"] == "PFE"]
    return data


def encode(data):
    return json.dumps(data).encode()


def test_snapshot_health_and_pfizer(tmp_path):
    raw = SNAPSHOT.read_bytes()
    with duckdb.connect() as db:
        sid = ingest(db, raw)
        assert sid == sha256(raw).hexdigest()
        assert ingest(db, raw) == sid
        capture = json.loads(raw)["asOf"]
        report = inspect_capture(db, capture)
        status = output(db, report, "status", None, None)
        assert status["rows"]["facts"] >= status["rows"]["validated_facts"] > 0
        assert status["rows"]["companies"] == len(report["companies"])
        if capture != ASOF:
            pytest.skip("Pfizer reference vintage unavailable")
        c = report["companies"]["PFE"]
        q = c["quarterly"][-8:]
        assert c["coverage"]["cik"] == "0000078003"
        assert q[-1]["id"] == "0000078003-26-000127"
        assert [
            (
                r["end"],
                r["sales"] / 1e6,
                r["profit"] / 1e6,
                (r["ocf"] - r["capex"]) / 1e6,
            )
            for r in q[-4:]
        ] == [
            ("2025-12-31", 17557, -1648, 4503),
            ("2026-03-29", 14451, 2687, 2179),
            ("2026-06-28", 15034, -248, 302),
            ("2026-09-27", 16583, 3242, 4802),
        ]
        t = c["coverage"]["ttm"]
        assert [t[k] / 1e6 for k in ("sales", "profit", "ocf", "fcf")] == [
            63625,
            4033,
            14173,
            11786,
        ]
        assert t["profitMargin"] == pytest.approx(4033 / 63625 * 100, abs=0.00001)
        prior = sum(r["sales"] for r in q[:4])
        assert t["salesGrowth"] == pytest.approx(
            (63625e6 / prior - 1) * 100, abs=0.00001
        )
        assert t["marginChange"] == pytest.approx(
            100 * (4033 / 63625 - sum(r["profit"] for r in q[:4]) / prior), abs=0.00001
        )
        assert t["marginChange"] == -9.31472
        assert statements(statement_inputs(report, "PFE"))["ocf"] == 14173e6
        trace = lineage(db, report, "PFE", "fcf")
        assert len(trace["ttm_inputs"]) == 4
        assert {r["metric"] for r in trace["observations"]} == {"ocf", "capex", "fcf"}
        assert evidence_tools(packet("PFE"))["quality"]["statement_quality"][
            "fcf_available"
        ]
        for sym in ("TSLA", "JPM", "AMD", "HON"):
            with pytest.raises(ValueError):
                statement_inputs(report, sym)
        assert plan(report)["initial_requests"] == 0
        old = inspect_capture(db, "2026-12-22T00:00:00Z")
        with pytest.raises(ValueError):
            statement_inputs(old, "PFE")
        assert plan(old)["initial_requests"] == 58
        assert plan(old)["requests_sent"] == 0
    assert raw == SNAPSHOT.read_bytes()


def test_revisions_and_rollback(extract, tmp_path):
    with duckdb.connect(str(tmp_path / "review.duckdb")) as db:
        migrate(db)
        migrate(db)
        sid = ingest(db, encode(extract))
        initial = extract["asOf"]
        later = deepcopy(extract)
        later["asOf"] = "2026-12-14T22:00:00Z"
        latest = later["issuers"][0]["quarterly"][-1]
        latest["amended"] = True
        latest["sales"] += 1
        second = ingest(db, encode(later))
        assert sid != second
        assert select_capture(db, initial)[0] == sid
        assert select_capture(db, later["asOf"])[0] == second
        assert select_capture(db, later["asOf"], sid)[0] == sid
        assert not inspect_capture(db, later["asOf"])["companies"]["PFE"]["coverage"][
            "ttm_ready"
        ]
        with pytest.raises(ValueError):
            select_capture(db, initial, second)
        with pytest.raises(ValueError):
            select_capture(db, "2020-01-01")
        with pytest.raises(ValueError):
            select_capture(db, "2020-01-01T00:00:00Z")
        later["asOf"] = "2026-12-15T22:00:00Z"
        later["rates"].append(later["rates"][0])
        with pytest.raises(duckdb.ConstraintException):
            ingest(db, encode(later))
        assert db.execute("select count(*) from captures").fetchone() == (2,)
        assert select_capture(db, initial)[2] == extract


@pytest.mark.parametrize(
    "field,value", [("cik", ""), ("exchange", "OTC"), ("symbol", "NOPE")]
)
def test_identity(extract, field, value):
    extract["issuers"][0][field] = value
    with duckdb.connect() as db, pytest.raises(ValueError):
        ingest(db, encode(extract))


@pytest.mark.parametrize(
    "change", ["future", "negative", "nan", "source", "duplicate", "units"]
)
def test_reject_or_quarantine(extract, change):
    c = extract["issuers"][0]
    r = c["quarterly"][-1]
    if change == "negative":
        r["capex"] = -1
        assert {"fcf", "capex"} <= {x[1] for x in problems(r, False)}
        return
    if change == "future":
        r["accepted"] = "2035-01-01T00:00:00Z"
    if change == "nan":
        r["profit"] = float("nan")
    if change == "source":
        extract["sources"]["PFE-facts"]["url"] = "https://invalid.example"
    if change == "duplicate":
        c["quarterly"].append(r)
    if change == "units":
        r["assets"] = "1 million"
    with duckdb.connect() as db, pytest.raises(ValueError):
        ingest(db, encode(extract))


def test_reconciliation(extract):
    c = extract["issuers"][0]
    r = c["quarterly"][-1]
    r["liabilities"] -= 2e6
    assert "balance" in [x[1] for x in problems(r, False)]
    assert "bank" in [x[1] for x in problems(r, True)]
    c["annual"][-1]["sales"] += 2e6
    assert "annual sales" in [x[3] for x in review(c)]
    assert fresh(None, date.today(), "curve") == "missing"
    assert fresh("2027-01-01", date(2026, 12, 31), "statement") == "future"


def test_private_build_restore_and_refusal(tmp_path, capsys):
    destination = tmp_path / "new"
    args = ["build", "--destination", str(destination)]
    run(args)
    result = json.loads(capsys.readouterr().out)
    with pytest.raises(FileExistsError):
        run(args)
    source = destination / "financial.duckdb"
    backup = tmp_path / "backup"
    restored = tmp_path / "restore"
    shutil.copytree(destination, backup)
    shutil.copytree(backup, restored)
    assert source.read_bytes() == (restored / source.name).read_bytes()
    with duckdb.connect(str(restored / source.name), read_only=True) as db:
        assert select_capture(db, result["captured"])[0] == result["vintage"]
        assert (
            db.execute("select count(*) from facts").fetchone()[0]
            == result["rows"]["facts"]
        )
    with pytest.raises(SystemExit):
        run(["refresh"])


def test_macro_revisions():
    import pandas as pd

    from aegis.financial import macro_as_of

    dates = pd.to_datetime(["2025-02-01", "2025-03-01"], utc=True)
    panel = pd.DataFrame(
        {
            "series": "synthetic",
            "observation": dates[0],
            "vintage": dates,
            "available_at": dates,
            "value": [2, 4],
            "unit": "pct",
        }
    )
    assert macro_as_of(panel, "2025-02-10T00:00Z").value.tolist() == [2]
    assert macro_as_of(panel, "2025-03-01T00:00Z").value.tolist() == [4]
    with pytest.raises(ValueError):
        macro_as_of(panel.assign(unit=["pct", "ratio"]), "2025-03-01T00:00Z")


def test_market_calendar_and_versions():
    import pandas as pd

    from aegis.financial import market_as_of

    panel = pd.DataFrame(
        {
            "security": "SIM",
            "session": pd.to_datetime(["2025-11-26", "2025-11-28"], utc=True),
            "available_at": pd.to_datetime(
                ["2025-11-26 22:00", "2025-11-28 18:15"], utc=True
            ),
            "open": 10,
            "close": [10, 5],
            "low": 5,
            "high": 11,
            "adjusted": 5,
            "volume": 4,
            "currency": "USD",
        }
    )
    start = "2025-11-26"
    end = "2025-11-28T19:00Z"
    assert market_as_of(panel, "SIM", start, end).review_action.tolist() == [
        False,
        True,
    ]
    assert len(market_as_of(panel, "SIM", start, "2025-11-28T18:59Z")) == 1
    revision = panel.iloc[1:].assign(
        close=7, available_at=pd.Timestamp("2025-11-28T20:00Z")
    )
    assert market_as_of(
        pd.concat([panel, revision]), "SIM", start, end
    ).close.tolist() == [10, 5]
    for bad in (
        panel.iloc[:1],
        panel.assign(volume=-1),
        panel.assign(high=2),
        pd.concat([panel, panel]),
    ):
        with pytest.raises(ValueError):
            market_as_of(bad, "SIM", start, end)


def test_identity_knowledge_and_reuse():
    from aegis.ops.roster import parse

    data = b"""security,issuer,ticker,index_id,effective,until,available_at,provider,confidence,name,sector,industry,cik
S,I,ABC,SP500,2020-01-01,2021-01-01,2020-01-02T00:00Z,fixture,1,Demo,A,B,1
T,J,ABC,SP500,2021-01-01,,2021-01-02T00:00Z,fixture,1,Demo2,C,D,2
"""
    assert [r["eligible"] for r in parse(data, date(2020, 6, 1))] == [True, False]
    assert [r["eligible"] for r in parse(data, date(2021, 1, 1))] == [False, False]
    assert [r["eligible"] for r in parse(data, date(2021, 2, 1))] == [False, True]
    assert all(
        r["status"] == "quarantined"
        for r in parse(
            data.replace(b"2020-01-01,2021", b"2020-01-01,2022"), date(2021, 2, 1)
        )
    )
