"""Model-directed research inside a bounded, checkpointed governance workflow."""

import asyncio
import json
import time
from typing import Literal

from ..contracts import Strict
from .claims import (
    SUPPLEMENTS,
    Finding,
    Grounded,
    Rebuttal,
    available,
    choices,
    cited,
    issues_by_stage,
    needs_follow_up,
    record,
)
from .evidence import evidence_tools, review_issues, vetoes
from .model import invoke, selector
from .store import BudgetExceeded, LeaseLost, Suspended, digest


class Plan(Strict):
    specialist: Literal["Macro", "Quant", "News"]
    question: str


class Revision(Strict):
    delegate: Literal["Fundamentals", "Quant", "Macro"]
    question: str


class Assessment(Grounded):
    follow_up: Literal["proceed", "Data", "Macro", "News", "Quant", "Fundamentals"]
    rationale: str
    question: str


class AnalystNote(Finding):
    request_evidence: Literal["none", "rates", "filings", "stress"]


class Control(Grounded):
    decision: Literal["pass", "veto"]
    reason: str


class Decision(Grounded):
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
        "Independently identify a downside or falsifier from your own evidence. A stress test is hypothetical, never an observed loss.",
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
SHORT = " One short sentence per text field. No factual assertions or numbers in prose."
CITE = (
    " Copy exactly one supplied citation object for your material evidence. "
    "Use null if none supports your view. Keep interpretation separate. "
    "Never present an assumption, scenario or forecast as an observation."
)


def mandate(t):
    return {
        "daily": "Daily market and filing update",
        "weekly": "Weekly investment committee review",
        "quarterly": "Quarterly earnings review. Explain changes in sales and profit.",
        "filing": "Assess the new filing and identify evidence to refresh.",
    }[t["kind"]]


def blind_context(t):
    return {"company": t["symbol"], "mandate": mandate(t)}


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
    submitted = run["events"][0]["detail"].get("execution")
    if submitted is not None and submitted != model.cfg.execution():
        raise PermissionError("Execution configuration changed")
    if model.cfg.hosted and (
        run["evidence"].get("price")
        or run["evidence"].get("experimental")
        or (submitted is None and run["provider"] != "openai")
    ):
        raise PermissionError("Hosted processing not allowed")
    policy = model.cfg.policy
    recorded_policy = policy.model_dump()
    policies = [e["detail"] for e in run["events"] if e["type"] == "committee_policy"]
    if not policies and t["stage"] == "plan":
        db.emit(t, "committee_policy", recorded_policy)
    elif (
        submitted is None
        and not policy.role_providers
        and policies == [policy.model_dump(exclude={"role_providers"})]
    ):
        # Keep the original committee-4 policy digest on pre-routing checkpoints.
        recorded_policy = policies[0]
    elif policies != [recorded_policy]:
        raise PermissionError("Run policy changed or incompatible checkpoint")
    if (
        # Reserve capacity for the mandatory route before spending any tokens.
        not policy.max_revisions
        or policy.max_tasks < 14
        or policy.max_tools < 10
        or len(run["tasks"]) + int(t["stage"] != "report") > policy.max_tasks
        or sum(task["stage"] == "revision" for task in run["tasks"])
        > policy.max_revisions
    ):
        raise BudgetExceeded("Task or revision limit")
    packet = run["evidence"]
    if digest(packet) != t["input_hash"]:
        raise ValueError("Bad evidence")
    validate_history(run["tasks"])
    past = {r["stage"]: r["result"] for r in run["tasks"] if r["state"] == "done"}
    tools = evidence_tools(packet)
    agent, stage = t["agent"], t["stage"]
    request = json.loads(t["request"])
    ctx = blind_context(t)
    flags = issues_by_stage(past, tools)
    if stage != "challenge" and t["kind"] == "quarterly":
        ctx["quarter"] = tools["quarter"]
    if stage != "challenge" and t["kind"] == "filing":
        ctx["new_filing"] = packet.get("trigger")

    async def ask(prompt, extra, schema):
        if issubclass(schema, Grounded):
            prompt += CITE
            if agent == "CIO":
                extra = {
                    **extra,
                    "citations": list(cited(past, tools).values()),
                    "validation": flags,
                }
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
            {
                "analysis": past["analysis"],
                "specialist": past["specialist"],
                "challenge": past["challenge"],
                "validation": flags,
            },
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
        if not needs_follow_up(assessment.model_dump(), past):
            if assessment.follow_up != "proceed":
                db.emit(
                    t, "delegation_skipped", {"reason": "Repeated revision or question"}
                )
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
    blocks = vetoes(packet) + [
        issue for k, reasons in flags.items() if k != "decision" for issue in reasons
    ]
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
                "disagreements": record(past, tools)["disagreements"],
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
    if sum(e["type"] == "tool_call" for e in run["events"]) >= policy.max_tools:
        raise BudgetExceeded("Tool limit")
    permissions = choices(stage, permissions, tools, past)
    if (
        stage == "specialist"
        and SUPPLEMENTS.get(past["analysis"]["request_evidence"]) == agent
    ):
        tool = past["analysis"]["request_evidence"]
        permissions = ROLES[agent][1]
    elif stage == "supplement":
        permissions = ROLES[agent][1]
        tool = request["requested_tool"]
    elif len(permissions) > 1:
        choice = await ask(
            purpose + " Select the financial tool most relevant to this task.",
            {} if stage == "challenge" else request,
            selector("ToolRequest", permissions),
        )
        tool = choice.tool
    else:
        tool = permissions[0]
    data = await invoke(db, t, tools, tool, permissions)
    review = stage in {"risk", "audit", "compliance"}
    schema = Control if review else Finding
    inputs = {"assignment": request, tool: data}
    if stage == "challenge":
        inputs = {tool: data}
        purpose += " This is a blind assessment. Leave disagrees_with empty."
    if not review:
        purpose += (
            " State your own interpretation. Use disagrees_with for earlier stage IDs "
            "you contest and explain why in conclusion, or use an empty list."
        )
    if stage == "analysis":
        schema = AnalystNote
        purpose += " You may request one more evidence item for a specialist, or none."
    if stage == "supplement":
        inputs = {"analyst_request": request["question"], tool: data}
    if stage == "revision":
        schema = Rebuttal
        inputs["original"] = past["analysis"]
        inputs["specialist"] = past["specialist"]
        inputs["validation"] = flags
        inputs["original_data"] = tools[past["analysis"]["source"]]
        inputs["challenge_data"] = tools[past["challenge"]["source"]]
        purpose += (
            " Identify the change from the original and justify it against the challenge "
            "using a new citation. Withdraw unsupported claims."
        )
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
    if review:
        inputs["validation"] = flags
    elif stage != "challenge":
        inputs["prior_stages"] = {
            task["stage"]: task["agent"]
            for task in run["tasks"]
            if task["stage"] in past
        }
    inputs["citations"] = list(available(stage, tool, tools, past).values())
    answer = await ask(
        purpose + " Answer from the supplied evidence alone.", inputs, schema
    )
    result = {**answer.model_dump(), "source": tool, "evidence_hash": digest(data)}
    new_flags = issues_by_stage({**past, stage: result}, tools).get(stage)
    if new_flags:
        db.emit(t, "evidence_flags", {"stage": stage, "issues": new_flags})
    if review and answer.decision == "veto":
        db.emit(t, "veto", {"role": agent, "reason": answer.reason})
    if stage == "data":
        child = step("analysis", "Fundamentals", question=past["plan"]["question"])
    elif (
        stage == "analysis"
        and answer.request_evidence != "none"
        and SUPPLEMENTS[answer.request_evidence] != past["plan"]["specialist"]
    ):
        target = SUPPLEMENTS[answer.request_evidence]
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
        )
    elif stage == "specialist":
        child = step("challenge", "Challenge")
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
        # Decision text is validated after it is produced, including CIO citations.
        if blocks != past["decision"]["vetoes"]:
            raise ValueError("Review gates changed")
        artifact = {
            "version": "committee-4",
            "policy": recorded_policy,
            "report": result,
            "research": record({**past, "report": result}, tools),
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


async def worker(db, model, once=False, stop=None):
    cfg = model.cfg
    db.marker("worker_config", cfg.execution())
    while not (stop and stop.is_set()):
        t = db.claim(cfg.provider, cfg.model, cfg.concurrency, hosted=cfg.hosted)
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
            remaining = t["created"] + cfg.policy.max_seconds - time.time()
            if remaining <= 0:
                raise BudgetExceeded("Time limit")
            timeout = db.begin_attempt(t, cfg.budgets, min(230, remaining))
            await asyncio.wait_for(perform(db, t, model), timeout=timeout)
        except Suspended:
            db.release(t)
        except LeaseLost:
            continue
        except Exception as error:  # noqa: BLE001 - isolate task failures without leaking provider text
            try:
                db.fail(
                    t,
                    type(error).__name__,
                    not isinstance(
                        error,
                        (PermissionError, BudgetExceeded, ValueError, TimeoutError),
                    ),
                )
            except LeaseLost:
                pass
        finally:
            pulse.cancel()
            await asyncio.gather(pulse, return_exceptions=True)
