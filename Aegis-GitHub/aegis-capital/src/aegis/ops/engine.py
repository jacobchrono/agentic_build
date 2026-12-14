"""Model-directed research inside a bounded, checkpointed governance workflow."""

import asyncio
import json
from typing import Literal

from ..contracts import Strict
from .evidence import evidence_tools, review_issues, vetoes
from .model import invoke, selector
from .store import BudgetExceeded, LeaseLost, digest


class Plan(Strict):
    specialist: Literal["Macro", "Quant", "News"]
    question: str


class Revision(Strict):
    delegate: Literal["Fundamentals", "Quant", "Macro"]
    question: str


class Assessment(Strict):
    follow_up: Literal["proceed", "Data", "Macro", "News", "Quant", "Fundamentals"]
    rationale: str
    question: str


class Finding(Strict):
    conclusion: str


class AnalystNote(Finding):
    request_evidence: Literal["none", "rates", "filings", "stress"]


class Control(Strict):
    decision: Literal["pass", "veto"]
    reason: str


class Decision(Strict):
    stance: Literal["positive", "neutral", "negative", "watch", "insufficient evidence"]
    thesis: str
    invalidation: str


# Role permissions are closed sets. An agent cannot create new recipients or tools.
ROLES = {
    "Data": ("Check fiscal period coverage and evidence gaps.", ("quality",)),
    "Fundamentals": (
        "Assess durability of earnings and cash generation.",
        ("fundamentals", "liquidity", "valuation"),
    ),
    "Quant": (
        "Test whether risk or valuation undermines the thesis.",
        ("valuation", "price_risk", "stress"),
    ),
    "Macro": (
        "Explain sensitivity to the Treasury yield and discount rates.",
        ("rates", "stress"),
    ),
    "News": (
        "Review SEC current-report item codes. Do not infer undisclosed events.",
        ("filings",),
    ),
    "Portfolio": (
        "Recommend a research priority for a diversified paper portfolio. Avoid sizing or trades.",
        ("valuation", "price_risk"),
    ),
    "Challenge": (
        "Name a concrete downside or weakness in the analyst's case. Challenge optimistic assumptions.",
        ("stress", "liquidity", "price_risk"),
    ),
    "Risk": (
        "Veto unacceptable losses or insufficient safeguards. Assess the bear sensitivity.",
        ("stress", "price_risk"),
    ),
    "Compliance": (
        "Check the private draft mandate and required human gate. Veto violations.",
        ("controls",),
    ),
    "Audit": (
        "Verify source coverage, filing identity and reconciliation. Veto unsupported evidence.",
        ("audit",),
    ),
    "Reporting": (
        "Summarize the decision and the main caveat as a private research note.",
        ("fundamentals", "valuation"),
    ),
}
CIO = "You are CIO managing an investment research committee. "
SHORT = " Use one short sentence per text field. Avoid all numeric claims."


def step(stage, agent, **request):
    return (stage, agent, request)


def validate_history(tasks):
    for task in tasks:
        if task["state"] != "done":
            continue
        role = task["agent"]
        result = task["result"]
        if role in ROLES and result.get("source") not in ROLES[role][1]:
            raise PermissionError("Unattributed specialist result")


async def perform(db, t, model):
    run = db.detail(t["run"])
    packet = run["evidence"]
    if digest(packet) != t["input_hash"]:
        raise ValueError("Bad evidence")
    validate_history(run["tasks"])
    past = {r["stage"]: r["result"] for r in run["tasks"] if r["state"] == "done"}
    tools = evidence_tools(packet)
    agent, stage = t["agent"], t["stage"]
    request = json.loads(t["request"])
    ctx = {
        "company": t["symbol"],
        "mandate": {
            "daily": "Daily market and filing update",
            "weekly": "Weekly investment committee review",
            "quarterly": "Quarterly earnings review. Explain changes in sales and profit.",
            "filing": "Assess the new filing and identify evidence to refresh.",
        }[t["kind"]],
    }
    if t["kind"] == "quarterly":
        ctx["quarter"] = tools["quarter"]
    if t["kind"] == "filing":
        ctx["new_filing"] = packet.get("trigger")

    async def ask(prompt, extra, schema):
        return await model.ask(db, t, prompt + SHORT, {**ctx, **extra}, schema)

    if stage == "plan":
        plan = await ask(
            CIO
            + "Choose the most relevant specialist. Choose the most material uncertainty for this mandate and pose a qualitative question about it. Do not ask for numbers. Do not assume outside events.",
            {
                "sector": packet["sector"],
                "fundamentals": tools["fundamentals"],
                "period": packet["quarters"][-1]["end"],
                "trigger": packet.get("trigger"),
            },
            Plan,
        )
        db.finish(t, plan.model_dump(), [step("data", "Data", question=plan.question)])
        return
    if stage == "reconsider":
        revision = await ask(
            CIO
            + "Assess the challenge. Choose who should revise the thesis and ask them to address the weakness.",
            {k: past[k] for k in ("analysis", "challenge")},
            Revision,
        )
        db.finish(
            t,
            revision.model_dump(),
            [
                step(
                    "revision",
                    revision.delegate,
                    question=revision.question,
                    weakness=past["challenge"]["conclusion"],
                )
            ],
        )
        return
    if stage == "assess":
        # A second research loop is optional. Controls cannot be skipped or repeated.
        assessment = await ask(
            CIO + "Evaluate whether the revised analysis resolves the challenge. "
            "If a material gap remains, ask one specialist a targeted question. "
            "Otherwise choose proceed. Give the evidence gap or resolution as the rationale.",
            {k: past[k] for k in ("plan", "analysis", "challenge", "revision")},
            Assessment,
        )
        if assessment.follow_up == "proceed":
            child = step(
                "portfolio",
                "Portfolio",
                revised=past["revision"]["conclusion"],
                assessment=assessment.rationale,
            )
        else:
            child = step(
                "follow_up",
                assessment.follow_up,
                question=assessment.question,
                gap=assessment.rationale,
                revision=past["revision"]["conclusion"],
            )
        db.finish(t, assessment.model_dump(), [child])
        return
    blocks = vetoes(packet)
    for k in ("risk", "audit", "compliance"):
        if k in past and past[k]["decision"] == "veto":
            blocks.append(k + " veto")
    if stage == "decision":
        decision = await ask(
            CIO
            + "Give a six-month paper research stance and a condition that would invalidate it. Vetoes require insufficient evidence.",
            {
                "reviews": {
                    k: past[k]
                    for k in (
                        "revision",
                        "challenge",
                        "portfolio",
                        "risk",
                        "audit",
                        "compliance",
                    )
                },
                "assessment": past.get("assess"),
                "further_evidence": past.get("follow_up"),
                "valuation": tools["valuation"],
                "vetoes": blocks,
            },
            Decision,
        )
        result = decision.model_dump()
        if blocks:
            result["stance"] = "insufficient evidence"
        result["vetoes"] = blocks
        db.finish(t, result, [step("report", "Reporting", decision=result)])
        return

    purpose, permissions = ROLES[agent]
    if stage == "supplement":
        tool = request["requested_tool"]
    elif len(permissions) > 1:
        choice = await ask(
            purpose + " Select the financial tool most relevant to this task.",
            request,
            selector("ToolRequest", permissions),
        )
        tool = choice.tool
    else:
        tool = permissions[0]
    data = await invoke(db, t, tools, tool, permissions)
    review = stage in {"risk", "audit", "compliance"}
    schema = Control if review else Finding
    inputs = {"assignment": request, tool: data}
    if stage == "analysis":
        schema = AnalystNote
        purpose += " You may request one more evidence item for a specialist, or none."
    if stage == "supplement":
        inputs = {"analyst_request": request["question"], tool: data}
    if stage == "revision":
        inputs["original_data"] = tools[past["analysis"]["source"]]
        inputs["challenge_data"] = tools[past["challenge"]["source"]]
        purpose += " Reassess the argument, correcting unsupported assumptions."
    if stage == "challenge":
        inputs["analyst_data"] = tools[past["analysis"]["source"]]
    if stage in {"audit", "compliance"}:
        # Do not prime independent reviewers with other reviewers' conclusions.
        inputs = {
            tool: data,
            "source_checks": tools["quality"],
            "revision": past["revision"]["conclusion"],
            "portfolio": past["portfolio"]["conclusion"],
            "follow_up": past.get("follow_up"),
        }
        if stage == "audit":
            inputs["revision_evidence"] = tools[past["revision"]["source"]]
        purpose += " Evaluate only your own mandate and explicitly state its limit."
    if stage == "risk":
        inputs["revision"] = past["revision"]
        inputs["hard_blocks"] = blocks
    answer = await ask(
        purpose + " Answer from the supplied evidence alone.", inputs, schema
    )
    result = {**answer.model_dump(), "source": tool, "evidence_hash": digest(data)}
    if review and answer.decision == "veto":
        db.emit(t, "veto", {"role": agent, "reason": answer.reason})
    if stage == "data":
        child = step("analysis", "Fundamentals", question=past["plan"]["question"])
    elif stage == "analysis" and answer.request_evidence != "none":
        target = {"rates": "Macro", "filings": "News", "stress": "Quant"}[
            answer.request_evidence
        ]
        child = step(
            "supplement",
            target,
            requested_tool=answer.request_evidence,
            question=past["plan"]["question"],
        )
    elif stage in ("analysis", "supplement"):
        child = step(
            "specialist",
            past["plan"]["specialist"],
            **past["plan"],
            supplemental=past.get("supplement", result).get("conclusion"),
        )
    elif stage == "specialist":
        child = step(
            "challenge", "Challenge", analyst=past["analysis"], specialist=result
        )
    elif stage == "challenge":
        child = step("reconsider", "CIO", weakness=answer.conclusion)
    elif stage == "revision":
        child = step("assess", "CIO", revision=answer.conclusion)
    elif stage == "follow_up":
        child = step(
            "portfolio",
            "Portfolio",
            revised=past["revision"]["conclusion"],
            additional_evidence=result,
        )
    elif stage == "portfolio":
        child = step("risk", "Risk", proposal=answer.conclusion)
    elif stage == "risk":
        child = step("audit", "Audit", risk=result)
    elif stage == "audit":
        child = step("compliance", "Compliance", audit=result)
    elif stage == "compliance":
        child = step("decision", "CIO", control=result)
    elif stage == "report":
        # Repeat independent evidence checks at the report boundary.
        for entry in [*past.values(), result]:
            if "source" in entry and entry["evidence_hash"] != digest(
                tools[entry["source"]]
            ):
                raise ValueError("Evidence changed during run")
        if blocks != past["decision"]["vetoes"]:
            raise ValueError("Review gates changed")
        artifact = {
            "version": "committee-3",
            "price": packet["price"],
            "shares": packet["shares"],
            "symbol": t["symbol"],
            "kind": t["kind"],
            "as_of": packet["as_of"],
            "status": "PRIVATE DRAFT",
            "horizon": "Six months",
            "evidence": t["input_hash"],
            "sources": packet["sources"],
            "vetoes": blocks,
            "decision": past["decision"],
            "quarter": packet["quarters"][-1],
            "summary": answer.conclusion,
            "reviews": past,
            "metrics": tools,
            "warning": "Unverified model opinions. Human review required. No trade or public release.",
        }
        issues = review_issues(artifact, packet)
        if issues:
            db.emit(t, "veto", {"role": "Evidence validation", "reasons": issues})
            artifact["vetoes"] = issues
            artifact["decision"] = {
                **artifact["decision"],
                "stance": "insufficient evidence",
            }
        db.finish(t, result, artifact=artifact)
        return
    else:
        raise ValueError("Unexpected stage")
    db.finish(t, result, [child])


async def worker(db, model, once=False):
    cfg = model.cfg
    while True:
        t = db.claim(cfg.provider, cfg.model, cfg.concurrency)
        if not t:
            if once:
                return
            await asyncio.sleep(1)
            continue

        async def keepalive(task=t):
            while True:
                await asyncio.sleep(40)
                db.renew(task)

        pulse = asyncio.create_task(keepalive())
        try:
            await asyncio.wait_for(perform(db, t, model), timeout=230)
        except LeaseLost:
            continue
        except Exception as error:  # noqa: BLE001 - isolate task failures without leaking provider text
            try:
                db.fail(
                    t,
                    type(error).__name__,
                    not isinstance(
                        error, (PermissionError, BudgetExceeded, ValueError)
                    ),
                )
            except LeaseLost:
                pass
        finally:
            pulse.cancel()
            await asyncio.gather(pulse, return_exceptions=True)
