"""Private, read-only projections of the queue, committee record and SDK receipts."""

import time
from datetime import UTC, datetime
from threading import Lock

from .claims import matches, references
from .evidence import evidence_tools, review_issues
from .store import Store, digest
from .verification import verify

INVALID = (KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError)


def offline(run):
    # The SDK fixture records provider=local but carries explicit synthetic markers.
    return (
        run["provider"] == "mock"
        or run["model"] == "synthetic"
        or (run["evidence"].get("price") or {}).get("source") == "Synthetic"
    )


def approval(run):
    review = run["review"]
    if (
        review
        and run["state"] == "reviewed"
        and review.get("sha256") == run["artifact_hash"]
        and review.get("reviewer")
        and isinstance(review.get("at"), (int, float))
        and [e["detail"] for e in run["events"] if e["type"] == "human_review"]
        == [review]
    ):
        return review
    return None


def evaluate(run):
    """Keep trace reconciliation, investment gates and historical sign-off separate."""
    artifact = run["artifact"]
    issues = []
    proof = None
    if artifact:
        issues = review_issues(artifact, run["evidence"])
        if run["provider"] in {"local", "openai"}:
            try:
                proof = verify(run)
            except INVALID:
                issues.append("Trace reconciliation failed")
        else:
            issues.append("No eligible execution trace")
        if any(not u["settled"] for u in run["usage"]):
            issues.append("Unsettled model usage")
        if run["state"] == "reviewed" and not approval(run):
            issues.append("Human review record mismatch")
    return proof, issues


def consumption(receipts, reservations):
    settled = [u for u in receipts if u["settled"]]
    holds = [u for u in receipts if not u["settled"]]
    bounds = [reservations.get(u["id"]) for u in holds]
    return {
        "receipts": len(settled),
        "open": len(holds),
        "input": sum(u["inputs"] for u in settled),
        "output": sum(u["outputs"] for u in settled),
        "reserved_tokens": sum(bounds) if all(bounds) else None,
        "estimate": sum(u["amount"] for u in settled),
        "reserved": sum(u["amount"] for u in holds),
    }


def summary(run, now, proof, issues):
    events = run["events"]
    artifact = run["artifact"] or {}
    policy = next((e["detail"] for e in events if e["type"] == "committee_policy"), {})
    reservations = {
        e["detail"]["id"]: e["detail"].get("tokens")
        for e in events
        if e["type"] == "reserved"
    }
    flags = artifact.get("research", {}).get("flags", {})
    tasks = []
    for t in run["tasks"]:
        log = [e for e in events if e["task"] == t["id"]]
        result = t["result"] or {}
        models = list(
            dict.fromkeys(
                e["detail"]["model"]
                for e in log
                if e["type"] == "model_request" and e["detail"].get("model")
            )
        )
        state = t["state"]
        if state == "active" and (t["lease"] or 0) <= now:
            state = "expired"
        errors = [
            i
            for e in log
            if e["type"] == "evidence_flags"
            for i in e["detail"]["issues"]
        ]
        errors.extend(flags.get(t["stage"], []))
        errors.extend(
            i
            for i in issues
            if i
            in {
                "Unverified numerical claim in " + t["stage"],
                "Unverified evidence for " + t["stage"],
                "Unverified numerical claim in summary"
                if t["stage"] == "report"
                else "",
            }
        )
        tasks.append(
            {
                "id": t["id"],
                "stage": t["stage"],
                "agent": t["agent"],
                "status": state,
                "assigned_model": policy.get("role_models", {}).get(
                    t["agent"], run["model"]
                ),
                "requested_models": models,
                "decision": result.get("decision"),
                "flags": list(dict.fromkeys(errors)),
                "tools": sum(e["type"] == "tool_call" for e in log),
                **consumption(
                    [u for u in run["usage"] if u["task"] == t["id"]], reservations
                ),
            }
        )
    demo = offline(run)
    status = run["state"]
    if status in {"draft", "reviewed"}:
        if not artifact or issues or not proof:
            status = "blocked"
        elif status == "draft":
            status = "demo" if demo else "pending"
    elif status == "running":
        states = {t["status"] for t in tasks}
        status = (
            "expired"
            if "expired" in states
            else "active"
            if "active" in states
            else "waiting"
        )
    failures = [e for e in events if e["type"] in {"failed", "retry"}]
    end = next((e["at"] for e in events if e["type"] in {"failed", "draft"}), None)
    return {
        **{
            k: run[k]
            for k in (
                "id",
                "symbol",
                "kind",
                "provider",
                "model",
                "created",
                "state",
                "budget",
            )
        },
        "offline": demo,
        "status": status,
        "issues": issues,
        "reconciled": bool(proof),
        "review": approval(run),
        "policy": policy,
        "tasks": tasks,
        "ended": end,
        "events": len(events),
        "updated": events[-1]["at"] if events else run["created"],
        "failure": {k: failures[-1][k] for k in ("task", "at", "type", "detail")}
        if failures
        else None,
        **consumption(run["usage"], reservations),
    }


def inspect_run(run):
    """Bind citations to actual successful tool responses, never to model prose."""
    proof, issues = evaluate(run)
    brief = summary(run, time.time(), proof, issues)
    tools = {}
    try:
        tools = evidence_tools(run["evidence"])
    except INVALID:
        # E.g. a queued or partial packet. A missing tool is never a match.
        pass
    if proof:
        # Historical control blocks are date sensitive and preserved by verify().
        tools["controls"] = run["artifact"]["metrics"]["controls"]
    checks = {}
    responses = {}
    for e in run["events"]:
        if e["type"] == "tool_result":
            result = e["detail"]
            name = result["name"]
            valid = name in tools and digest(result["value"]) == digest(tools[name])
            checks[e["id"]] = valid
            if valid:
                responses[e["task"]] = (
                    e["id"],
                    references(name, result["value"]),
                )
    for row, t in zip(brief["tasks"], run["tasks"], strict=True):
        ref = (t["result"] or {}).get("citation")
        if not ref:
            continue
        # CIO can reuse an earlier committee citation. Specialists must cite their own tool.
        for task, (event, refs) in responses.items():
            if task != t["id"] and not (t["agent"] == "CIO" and task < t["id"]):
                continue
            if ref["evidence_id"] in refs:
                row["tool_event"] = event
                row["citation_matches"] = matches(ref, refs)
                row["tool_value"] = refs[ref["evidence_id"]]
                if row["citation_matches"]:
                    break
    return {"run": run, "summary": brief, "tool_checks": checks, "evaluation": proof}


class Overview:
    """Cache summaries only while the database, UTC date and lease status are unchanged."""

    def __init__(self):
        self.lock = Lock()
        self.key = None
        self.expires = 0
        self.rows = []

    def read(self, conn, month_limit):
        with self.lock:
            now = time.time()
            day = datetime.fromtimestamp(now, UTC)
            key = conn.execute("PRAGMA data_version").fetchone()[0], day.date()
            if self.key != key or now >= self.expires:
                with conn:
                    conn.execute("BEGIN")
                    self._load(
                        conn,
                        now,
                        day.replace(
                            day=1, hour=0, minute=0, second=0, microsecond=0
                        ).timestamp(),
                    )
                self.key = key
            return {
                "as_of": now,
                "runs": self.rows,
                "month_used": self.month_used,
                "month_limit": month_limit,
            }

    def _load(self, conn, now, month_start):
        rows = []
        self.expires = conn.execute(
            "SELECT min(lease) FROM tasks WHERE state='active' AND lease>?", (now,)
        ).fetchone()[0] or float("inf")
        self.month_used = conn.execute(
            "SELECT coalesce(sum(amount),0) FROM usage WHERE at>=?", (month_start,)
        ).fetchone()[0]
        for meta in conn.execute(
            "SELECT id,symbol,kind,created,state,provider,model FROM runs ORDER BY created DESC,id"
        ):
            try:
                run = Store.read_detail(conn, meta["id"])
                rows.append(summary(run, now, *evaluate(run)))
            except INVALID:
                # An unreadable run may not hide the rest or qualify for review.
                rows.append(
                    {
                        **dict(meta),
                        "status": "unavailable",
                        "offline": None,
                        "tasks": [],
                        "issues": ["Record integrity error"],
                    }
                )
        self.rows = rows
