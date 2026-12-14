"""Offline contract tests only. No language model is used in this module."""

import asyncio
import json
from datetime import UTC, datetime

import pytest

from aegis.ops.engine import Control, Decision, Finding, Plan, Revision, worker
from aegis.ops.evidence import SNAPSHOT, packet, valuation, vetoes
from aegis.ops.model import Config, invoke
from aegis.ops.store import Store, digest


class Scripted:
    cfg = Config(provider="mock", model="offline-test")

    async def ask(self, db, t, instruction, context, schema):
        if schema == Plan:
            return Plan(specialist="News", question="Test plan")
        if schema == Revision:
            return Revision(delegate="Quant", question="Test revision")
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
