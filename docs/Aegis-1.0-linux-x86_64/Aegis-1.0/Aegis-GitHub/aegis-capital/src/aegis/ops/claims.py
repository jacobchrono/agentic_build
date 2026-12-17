"""Packet-scoped citation IDs, independent tool choices and replayable review rules."""

import re
from typing import Literal

from pydantic import Field

from ..contracts import Strict
from .store import digest


class Citation(Strict):
    evidence_id: str
    kind: Literal["observed", "calculated", "assumption"]
    value: float | str | bool


class Grounded(Strict):
    # An unavailable source must be reported as null. It always blocks review.
    citation: Citation | None


class Finding(Grounded):
    conclusion: str = Field(min_length=1)
    interpretation: Literal["opinion", "forecast", "assumption"]
    disagrees_with: list[str]


class Rebuttal(Finding):
    changed: str = Field(min_length=1)
    justification: str = Field(min_length=1)


# All IDs are relative to the immutable packet hash and the existing tool ledger.
OBSERVED = {
    "quality.period",
    "quality.filed",
    "liquidity.cash_usd",
    "liquidity.long_term_debt_usd",
    "rates.ten_year_pct",
    "valuation.close",
    "stress.reference_usd",
    "audit.filing",
    "controls.human_review_required",
    "controls.execution",
}
ASSUMPTIONS = {
    "stress.cash_flow_shock_pct",
    "stress.yield_shock_pp",
    "valuation.assumed_yield_pct",
}
RESEARCH = (
    "analysis",
    "supplement",
    "specialist",
    "challenge",
    "revision",
    "follow_up",
)
ORDER = (
    "plan",
    "data",
    "analysis",
    "supplement",
    "specialist",
    "challenge",
    "reconsider",
    "revision",
    "assess",
    "follow_up",
    "portfolio",
    "risk",
    "audit",
    "compliance",
    "decision",
    "report",
)
# The same close and the same downside calculation appear in two tools.
ALIASES = {
    "stress.reference_usd": "valuation.close",
    "stress.stress_usd": "valuation.stress_usd",
}


def references(tool, data):
    """Expose only present scalar observations or calculations, never inferred facts."""
    if tool == "filings":
        fields = {
            f"{i}.items.{j}": code
            for i, row in enumerate(data)
            for j, code in enumerate(row["items"])
        }
    else:
        fields = data
    result = {}
    for field, value in sorted(fields.items()):
        if (
            value is None
            or field in {"date", "available", "snapshot"}
            or isinstance(value, list)
        ):
            continue
        key = f"{tool}.{field}"
        kind = (
            "assumption"
            if key in ASSUMPTIONS
            else "observed"
            if key in OBSERVED or tool == "filings"
            else "calculated"
        )
        result[key] = {"evidence_id": key, "kind": kind, "value": value}
    return result


def canonical(key):
    return ALIASES.get(key, key)


def available(stage, tool, tools, past):
    """Allow only evidence retrieved by this role in the current stage."""
    refs = references(tool, tools[tool])
    if stage in RESEARCH:
        used = {
            canonical(row["citation"]["evidence_id"])
            for row in past.values()
            if row.get("citation")
        }
        refs = {
            k: v
            for k, v in refs.items()
            if canonical(k) not in used and v["kind"] != "assumption"
        }
    if stage == "challenge":
        # The valuation view already exposes the stress calculation.
        used_tools = {r.get("source") for r in past.values()}
        if tool in used_tools or (tool == "stress" and "valuation" in used_tools):
            return {}
        # Require actual downside evidence, not merely a different field name.
        # These are challenge candidates, not investment thresholds or vetoes.
        data = tools[tool]

        def adverse(key, value):
            if key == "liquidity.current_ratio":
                return value < 1
            if key == "liquidity.long_term_debt_usd":
                return data.get("cash_usd") is not None and value > data["cash_usd"]
            if key == "price_risk.drawdown_pct":
                return value < 0
            if key == "stress.stress_usd":
                return (
                    data.get("reference_usd") is not None
                    and value < data["reference_usd"]
                )
            return False

        refs = {k: v for k, v in refs.items() if adverse(k, v["value"])}
    return refs


def choices(stage, permissions, tools, past):
    """Prefer new, usable views. Never broaden the role's permissions."""
    usable = tuple(k for k in permissions if available(stage, k, tools, past))
    if stage in RESEARCH:
        used = {row.get("source") for row in past.values()}
        fresh = tuple(k for k in usable if k not in used)
        if stage == "challenge" and not fresh:
            # Record the evidence gap without spending a turn choosing empty views.
            fallback = next((k for k in permissions if k not in used), permissions[0])
            return (fallback,)
        if fresh:
            return fresh
    return usable or permissions


def cited(past, tools):
    """CIO may cite only verified values already retrieved in the committee."""
    valid = {}
    for row in past.values():
        if "source" not in row:
            continue
        refs = references(row["source"], tools[row["source"]])
        ref = row.get("citation")
        if matches(ref, refs):
            valid[ref["evidence_id"]] = ref
    return valid


def matches(ref, refs):
    if not ref:
        return False
    expected = refs.get(ref["evidence_id"])
    # Python would otherwise equate true and 1.
    return expected == ref and isinstance(expected["value"], bool) == isinstance(
        ref["value"], bool
    )


NUMERIC = re.compile(
    r"\d|[%$€£]|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|trillion|"
    r"percent|bps|double[ds]?|triple[ds]?|half|twice)\b",
    re.IGNORECASE,
)
TEXT = (
    "question",
    "conclusion",
    "rationale",
    "reason",
    "thesis",
    "invalidation",
    "changed",
    "justification",
)


def normalized(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def issues_by_stage(rows, tools):
    """Replay in workflow order even after JSON keys have been sorted."""
    past, seen, issues = {}, set(), {}
    for stage in ORDER:
        if stage not in rows:
            continue
        row = rows[stage]
        flags = []
        if any(NUMERIC.search(row.get(k, "")) for k in TEXT):
            flags.append(f"Unverified numerical claim in {stage}")
        if stage not in {"plan", "reconsider"}:
            tool = row.get("source")
            refs = available(stage, tool, tools, past) if tool else cited(past, tools)
            ref = row.get("citation")
            if not matches(ref, refs):
                flags.append(f"Unsupported or reused evidence in {stage}")
                if (
                    ref
                    and type(ref["value"]) in (float, int)
                    and f"Unverified numerical claim in {stage}" not in flags
                ):
                    flags.append(f"Unverified numerical claim in {stage}")
                if stage == "challenge":
                    flags.append("No independent counterevidence")
        if stage in (*RESEARCH, "portfolio"):
            text = normalized(row["conclusion"])
            if not text or text in seen:
                flags.append(f"Repeated or empty reasoning in {stage}")
            seen.add(text)
        if stage == "revision":
            delta = [normalized(row[k]) for k in ("changed", "justification")]
            if not all(delta) or len(set(delta)) < 2 or any(d in seen for d in delta):
                flags.append("Unsubstantiated revision")
        targets = row.get("disagrees_with", [])
        if len(set(targets)) != len(targets) or not set(targets) <= past.keys():
            flags.append(f"Invalid dissent target in {stage}")
        if flags:
            issues[stage] = flags
        past[stage] = row
    return issues


def record(rows, tools):
    """Seal dissent and the evidence delta, including failed attempts, for human review."""
    revision = rows["revision"]
    return {
        "flags": issues_by_stage(rows, tools),
        "disagreements": [
            {
                "stage": k,
                "against": target,
                "citation": rows[k]["citation"],
                "reason": rows[k]["conclusion"],
            }
            for k in ORDER
            if k in rows
            for target in rows[k].get("disagrees_with", [])
        ],
        "revision": {
            "original": digest(rows["analysis"]),
            "challenge": digest(rows["challenge"]),
            "instruction": rows["reconsider"]["question"],
            "changed": revision["changed"],
            "added": revision["citation"],
            "justification": revision["justification"],
        },
    }


SUPPLEMENTS = {"rates": "Macro", "filings": "News", "stress": "Quant"}


def needs_follow_up(assessment, past):
    """Skip an already asked question or an attempt to extend a repeated rebuttal."""
    question = normalized(assessment["question"])
    return (
        assessment["follow_up"] != "proceed"
        and bool(question)
        and all(
            question != normalized(past[k]["question"]) for k in ("plan", "reconsider")
        )
        and all(
            normalized(past["revision"]["conclusion"])
            != normalized(past[k]["conclusion"])
            for k in ("analysis", "specialist", "challenge", "supplement")
            if k in past
        )
    )
