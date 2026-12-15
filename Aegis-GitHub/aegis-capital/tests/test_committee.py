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
        citation = (context.get("citations") or [None])[0]
        if schema == Plan:
            return Plan(specialist="News", question="Test plan")
        if schema == Assessment:
            return Assessment(
                citation=citation,
                follow_up="Data",
                rationale="Test gap",
                question="Verify",
            )
        if schema == Revision:
            return Revision(delegate="Quant", question="Test revision")
        if issubclass(schema, Finding):
            fields = {}
            if "request_evidence" in schema.model_fields:
                fields["request_evidence"] = "none"
            if "changed" in schema.model_fields:
                fields.update(
                    changed="Reduced conviction",
                    justification="Sensitivity warrants caution",
                )
            return schema(
                citation=citation,
                conclusion="Review by " + t["agent"] + " " + t.get("stage", ""),
                interpretation="opinion",
                disagrees_with=[],
                **fields,
            )
        if schema == Control:
            return Control(
                citation=citation,
                decision="veto" if t["agent"] == "Risk" else "pass",
                reason="Test gate",
            )
        if schema == Decision:
            return Decision(
                citation=citation, stance="positive", thesis="Test", invalidation="Test"
            )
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


def offline_run(tmp_path, monkeypatch, *, scenario=None, policy=None, expired=False):
    """Synthetic SDK responses and synthetic rates. Isolated test database only."""
    from types import SimpleNamespace

    from agents import Runner

    from aegis.ops import evidence
    from aegis.ops.model import SDK

    db = Store(tmp_path / "synthetic.db")
    p = packet("IBM")
    p["price"] = {
        "date": "2026-12-11",
        "close": 100,
        "drawdown_pct": -5,
        "source": "Synthetic",
        "sha256": "0" * 64,
    }
    monkeypatch.setattr(
        evidence,
        "datetime",
        type(
            "Clock",
            (),
            {"now": staticmethod(lambda tz: datetime(2026, 12, 13, tzinfo=tz))},
        ),
    )
    from aegis.ops.model import Policy

    cfg = Config(provider="local", model="synthetic", policy=policy or Policy())
    key = db.submit(p, "weekly", "local", "synthetic", 0)

    if expired:
        with db.transaction() as con:
            con.execute("UPDATE runs SET created=0 WHERE id=?", (key,))

    async def stub(agent, payload, **kwargs):
        assert agent.model.model == cfg.policy.role_models.get(agent.name, cfg.model)
        schema = agent.output_type
        context = json.loads(payload)
        citation = (context.get("citations") or [None])[0]
        if schema is Control:
            output = Control(
                citation=citation, decision="pass", reason="Synthetic test"
            )
        elif schema is Assessment:
            output = Assessment(
                citation=citation,
                follow_up="proceed",
                rationale="Test",
                question="Test",
            )
        else:
            output = await Scripted().ask(
                None, {"agent": agent.name}, "", context, schema
            )
        if scenario:
            output = scenario(agent.name, context, output)
        return SimpleNamespace(
            context_wrapper=SimpleNamespace(
                usage=SimpleNamespace(input_tokens=1, output_tokens=1)
            ),
            final_output_as=lambda *args, **kw: output,
        )

    monkeypatch.setattr(Runner, "run", stub)
    asyncio.run(worker(db, SDK(cfg), once=True))
    return db, db.detail(key)


def test_review_requires_accounted_trace_and_exact_hash(tmp_path, monkeypatch):
    from aegis.ops.verification import verify

    db, trace = offline_run(tmp_path, monkeypatch)
    key = trace["id"]
    assert trace["state"] == "draft"
    from aegis.ops.report import printable

    report = printable(trace)
    assert "Awaiting review" in report and trace["artifact_hash"] in report
    proof = verify(trace)
    assert proof["tasks"] == 14 and not proof["review_issues"]
    with pytest.raises(PermissionError):
        db.approve(key, "wrong", "tester")
    original = trace["artifact_hash"]
    tool = next(e for e in trace["events"] if e["type"] == "tool_result")
    tool["detail"]["value"] = {}
    with pytest.raises(ValueError, match="Tool mismatch"):
        verify(trace)
    db.approve(key, original, "tester")
    assert db.detail(key)["state"] == "reviewed"
    with pytest.raises(PermissionError):
        db.approve(key, original, "tester")


@pytest.mark.parametrize("repeat", [False, True])
def test_contradictory_committee(tmp_path, monkeypatch, repeat):
    """Positive trailing growth competes with weak liquidity and a fabricated margin."""
    from aegis.ops.claims import Rebuttal
    from aegis.ops.model import Config
    from aegis.ops.report import printable
    from aegis.ops.verification import verify

    monkeypatch.setenv("AEGIS_PROVIDER", "local")
    monkeypatch.setenv(
        "AEGIS_ROLE_MODELS", '{"Challenge":"independent-test","Audit":"review-test"}'
    )
    policy = Config.env().policy
    original = "Growth supports the optimistic case."

    def scenario(role, ctx, answer):
        if isinstance(answer, Plan):
            return Plan(specialist="Macro", question="Should we prioritize the upside?")
        if isinstance(answer, Revision):
            assert (
                "Unverified numerical claim in specialist"
                in ctx["validation"]["specialist"]
            )
            return Revision(
                delegate="Quant",
                question="Reassess the downside and withdraw the unsupported margin.",
            )
        if isinstance(answer, Assessment):
            return answer.model_copy(
                update={"follow_up": "Macro" if repeat else "proceed"}
            )
        if hasattr(answer, "tool"):
            tool = {
                "Fundamentals": "fundamentals",
                "Macro": "rates",
                "Challenge": "liquidity",
                "Quant": "price_risk",
            }.get(role, answer.tool)
            return type(answer)(tool=tool)
        if isinstance(answer, Rebuttal):
            assert ctx["original"]["conclusion"] == original
            return Rebuttal(
                citation=next(
                    c
                    for c in ctx["citations"]
                    if c["evidence_id"] == "price_risk.drawdown_pct"
                ),
                changed="Withdrew the margin assertion and reduced conviction.",
                justification="Drawdown adds market downside to the funding risk.",
                conclusion=original.upper().rstrip(".")
                if repeat
                else "Liquidity pressure warrants caution.",
                interpretation="opinion",
                disagrees_with=["analysis", "plan"],
            )
        if role == "Fundamentals":
            ref = next(
                c
                for c in ctx["citations"]
                if c["evidence_id"] == "fundamentals.ttm_growth_pct"
            )
            assert ref["value"] > 0
            return type(answer)(
                citation=ref,
                conclusion=original,
                interpretation="opinion",
                disagrees_with=[],
                request_evidence="rates",
            )
        if role == "Macro":
            assert original not in json.dumps(ctx)
            # Deliberately mismatched value, including a false numerical claim in prose.
            ref = {**ctx["citations"][0], "value": 999.0}
            return Finding(
                citation=ref,
                conclusion="Operating margin is 999%.",
                interpretation="forecast",
                disagrees_with=[],
            )
        if role == "Challenge":
            assert set(ctx) == {"company", "mandate", "liquidity", "citations"}
            assert ctx["liquidity"]["current_ratio"] < 1
            return Finding(
                citation=ctx["citations"][0],
                conclusion="Short-term funding pressure threatens resilience.",
                interpretation="opinion",
                disagrees_with=[],
            )
        return answer

    db, trace = offline_run(tmp_path, monkeypatch, scenario=scenario, policy=policy)
    assert trace["state"] == "draft"
    proof = verify(trace)
    a = trace["artifact"]
    assert proof["tasks"] == 14 and proof["tool_calls"] == 10
    assert a["decision"]["stance"] == "insufficient evidence"
    assert all(
        a["reviews"][gate]["decision"] == "pass"
        for gate in ("risk", "audit", "compliance")
    )
    assert "Unverified numerical claim in specialist" in proof["review_issues"]
    assert "Unsupported or reused evidence in specialist" in proof["review_issues"]
    assert (
        "Repeated or empty reasoning in revision" in proof["review_issues"]
    ) is repeat
    assert not any(t["stage"] in ("supplement", "follow_up") for t in trace["tasks"])
    research = a["research"]
    assert [x["against"] for x in research["disagreements"]] == ["analysis", "plan"]
    delta = research["revision"]
    assert delta["original"] == digest(a["reviews"]["analysis"])
    assert delta["added"]["evidence_id"] == "price_risk.drawdown_pct"
    assert delta["changed"] and delta["justification"]
    assert (
        a["reviews"]["challenge"]["citation"]["evidence_id"]
        == "liquidity.current_ratio"
    )
    report = printable(trace)
    assert "Blocked" in report and "999%" not in report
    if not repeat:
        assert "Disagrees with" in report and delta["changed"] in report
    with pytest.raises(PermissionError, match="veto"):
        db.approve(trace["id"], trace["artifact_hash"], "reviewer")
    requests = [e["detail"] for e in trace["events"] if e["type"] == "model_request"]
    blind = next(r for r in requests if r["model"] == "independent-test")
    blind["input"]["proposal"] = original
    with pytest.raises(ValueError, match="primed"):
        verify(trace)


@pytest.mark.parametrize("limit", ["tasks", "tools", "seconds", "revisions", "tokens"])
def test_policy_exhaustion_fails_closed(tmp_path, monkeypatch, limit):
    from aegis.ops.model import Policy

    policy = Policy(**{"max_" + limit: 0 if limit == "revisions" else 1})
    db, trace = offline_run(
        tmp_path, monkeypatch, policy=policy, expired=limit == "seconds"
    )
    assert trace["state"] == "failed" and trace["artifact"] is None
    assert trace["events"][-1]["detail"]["error"] == "BudgetExceeded"
    assert len(trace["tasks"]) <= policy.max_tasks
    assert sum(e["type"] == "tool_call" for e in trace["events"]) <= policy.max_tools
    if limit in ("seconds", "tokens"):
        assert not trace["usage"]
    with pytest.raises(PermissionError):
        db.approve(trace["id"], None, "reviewer")


def test_citation_binding_and_counterevidence():
    from aegis.ops.claims import available, issues_by_stage, references

    tools = {
        "stress": {"cash_flow_shock_pct": -20, "stress_usd": 140, "reference_usd": 100},
        "rates": {"ten_year_pct": 4.5},
    }
    assert not available("challenge", "stress", tools, {})
    assert (
        references("stress", tools["stress"])["stress.cash_flow_shock_pct"]["kind"]
        == "assumption"
    )
    for ref in (
        None,
        {"evidence_id": "invented", "kind": "observed", "value": 4.5},
        {"evidence_id": "rates.ten_year_pct", "kind": "calculated", "value": 4.5},
        {"evidence_id": "rates.ten_year_pct", "kind": "observed", "value": 5.0},
    ):
        row = {"source": "rates", "conclusion": "Uncertain", "citation": ref}
        assert (
            "Unsupported or reused evidence in specialist"
            in issues_by_stage({"specialist": row}, tools)["specialist"]
        )


def test_unknown_usage_keeps_token_hold(tmp_path):
    from aegis.ops.store import BudgetExceeded

    db = Store(tmp_path / "tokens.db")
    db.submit({"symbol": "TEST"}, "weekly", "local", "test", 0)
    t = db.claim("local", "test", 1)
    db.reserve(t, 0, 0, tokens=9, token_limit=10)
    with pytest.raises(BudgetExceeded):
        Store(db.path).reserve(t, 0, 0, tokens=2, token_limit=10)


@pytest.mark.parametrize("reviewer", ["Risk", "Audit", "Compliance"])
def test_each_review_remains_binding(tmp_path, monkeypatch, reviewer):
    from aegis.ops.verification import verify

    def veto(role, context, answer):
        if role == reviewer and isinstance(answer, Control):
            return answer.model_copy(update={"decision": "veto"})
        return answer

    db, trace = offline_run(tmp_path, monkeypatch, scenario=veto)
    assert reviewer.lower() + " veto" in verify(trace)["review_issues"]
    assert trace["artifact"]["decision"]["stance"] == "insufficient evidence"
    with pytest.raises(PermissionError):
        db.approve(trace["id"], trace["artifact_hash"], "reviewer")
