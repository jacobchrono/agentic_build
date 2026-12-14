"""Offline contract tests only. No language model is used in this module."""

import asyncio
import json
from datetime import UTC, datetime

import pytest

from aegis.ops.engine import (
    Assessment,
    Control,
    Decision,
    Finding,
    Plan,
    Revision,
    worker,
)
from aegis.ops.evidence import SNAPSHOT, packet, valuation, vetoes
from aegis.ops.model import Config, invoke
from aegis.ops.store import Store, digest


class Scripted:
    cfg = Config(provider="mock", model="offline-test")

    async def ask(self, db, t, instruction, context, schema):
        if schema == Plan:
            return Plan(specialist="News", question="Test plan")
        if schema == Assessment:
            return Assessment(follow_up="Data", rationale="Test gap", question="Verify")
        if schema == Revision:
            return Revision(delegate="Quant", question="Test revision")
        if schema.__name__ == "AnalystNote":
            return schema(conclusion="Mock", request_evidence="none")
        if schema == Finding:
            return Finding(conclusion="Test observation")
        if schema == Control:
            return Control(
                decision="veto" if t["agent"] == "Risk" else "pass", reason="Test gate"
            )
        if schema == Decision:
            return Decision(stance="positive", thesis="Test", invalidation="Test")
        return schema(tool=schema.model_json_schema()["properties"]["tool"]["enum"][0])


def test_mock_committee_cannot_override_veto(tmp_path):
    db = Store(tmp_path / "test.db")
    run = db.submit(packet("IBM"), "weekly", "mock", "offline-test", 0)
    asyncio.run(worker(db, Scripted(), once=True))
    trace = db.detail(run)
    assert trace["state"] == "draft"
    assert trace["artifact"]["decision"]["stance"] == "insufficient evidence"
    assert "risk veto" in trace["artifact"]["vetoes"]
    assert trace["tasks"][3]["agent"] == "News"
    assert trace["tasks"][6]["agent"] == "Quant"
    assert trace["tasks"][7]["stage"] == "assess"
    assert trace["tasks"][8]["agent"] == "Data"
    assert trace["tasks"][8]["request"]["question"] == "Verify"
    assert any(e["type"] == "tool_result" for e in trace["events"])
    with pytest.raises(PermissionError):
        db.approve(run, trace["artifact_hash"], "tester")
    with db.transaction() as con:
        con.execute("UPDATE runs SET evidence='{}'")
    with pytest.raises(ValueError, match="Integrity"):
        db.detail(run)


def test_evidence_and_price_gate(tmp_path):
    p = packet("IBM")
    assert vetoes(p, datetime(2026, 12, 13, tzinfo=UTC))
    p.update(
        {
            "price": {"close": 10},
            "ttm": {"fcf": 70},
            "shares": {"value": 100},
            "ten_year": 5,
        }
    )
    v = valuation(p)
    assert v["base_usd"] == 10 and v["stress_usd"] == 7 and v["upside_usd"] == 12.83
    raw = json.loads(SNAPSHOT.read_bytes())
    raw["issuers"][0]["ttm"]["sales"] = 0
    path = tmp_path / "edited.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        packet(raw["issuers"][0]["symbol"], path)


def test_no_permissions_by_default(monkeypatch):
    monkeypatch.setenv("AEGIS_PROVIDER", "openai")
    monkeypatch.delenv("AEGIS_ALLOW_SPEND", raising=False)
    with pytest.raises(PermissionError):
        Config.env()
    with pytest.raises(PermissionError):
        asyncio.run(invoke(None, None, {}, "private", ("audit",)))
    assert digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})


def test_schedules_and_filing_idempotence(tmp_path):
    from aegis.ops.schedule import changed, filings, periodic, tick
    from aegis.public_sources import ISSUERS

    cfg = Scripted.cfg
    db = Store(tmp_path / "jobs.db")
    now = datetime(2026, 10, 1, 22, tzinfo=UTC)
    assert [k for k, _ in periodic(now)] == ["daily", "quarterly"]
    assert [k for k, _ in periodic(datetime(2026, 10, 3, 12, tzinfo=UTC))] == ["weekly"]
    assert tick(db, cfg, ["IBM"], now) == tick(db, cfg, ["IBM"], now)
    p = packet("IBM")
    payload = {
        "cik": ISSUERS["IBM"][0],
        "tickers": ["IBM"],
        "filings": {
            "recent": {
                "form": ["8-K", "10-Q"],
                "accessionNumber": ["0000000000-26-000001", "0000000000-26-000002"],
                "acceptanceDateTime": ["2026-09-01T01:00Z", "2026-10-02T01:00Z"],
            }
        },
    }
    assert changed(db, cfg, p, filings("IBM", payload, now)) == []
    items = filings("IBM", payload, datetime(2026, 10, 3, tzinfo=UTC))
    assert len(changed(db, cfg, p, items)) == 1
    assert changed(db, cfg, p, items) == []


def test_numerical_claims_cannot_pass():
    from aegis.ops.evidence import review_issues

    p = packet("IBM")
    a = {
        "reviews": {"analysis": {"conclusion": "Income rose 66%."}},
        "summary": "No decision",
        "evidence": digest(p),
        "metrics": {"valuation": valuation(p)},
    }
    assert "Unverified numerical claim in analysis" in review_issues(a, p)
