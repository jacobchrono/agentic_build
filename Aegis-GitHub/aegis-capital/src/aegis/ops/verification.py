"""Reconcile recorded handoffs and model receipts. This cannot verify opinions."""

from .evidence import evidence_tools, review_issues
from .store import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(trace):
    """Check observable lineage against the frozen packet and the actual task results."""
    from .engine import ROLES

    a, p = trace["artifact"], trace["evidence"]
    require(trace["provider"] in {"local", "openai"} and a, "Live draft required")
    require(
        digest(p) == trace["input_hash"] == a["evidence"]
        and digest(a) == trace["artifact_hash"],
        "Digest mismatch",
    )
    require(
        a["sources"] == p["sources"] and p["symbol"] == a["symbol"] == trace["symbol"],
        "Attribution mismatch",
    )
    require(
        a["version"] in {"committee-1", "committee-2", "committee-3"},
        "Unknown protocol",
    )
    require(a["kind"] == trace["kind"] and a["as_of"] == p["as_of"], "Mandate mismatch")
    metrics = evidence_tools(p)
    # Freshness is checked again for approval. Replays use the original date-sensitive controls.
    checks = a["metrics"]["controls"]
    require(
        checks.get("human_review_required") is True
        and checks.get("execution") is False,
        "Unsafe controls",
    )
    metrics["controls"] = checks
    if a["version"] != "committee-3" and "quarter" not in a["metrics"]:
        metrics.pop("quarter")
    require(metrics == a["metrics"], "Tool recalculation mismatch")
    reviews = a["reviews"]
    route = {"plan": "CIO", "data": "Data", "analysis": "Fundamentals"}
    request = reviews["analysis"].get("request_evidence", "none")
    if request != "none":
        route["supplement"] = {"filings": "News", "stress": "Quant", "rates": "Macro"}[
            request
        ]
    route.update(
        specialist=reviews["plan"]["specialist"],
        challenge="Challenge",
        reconsider="CIO",
        revision=reviews["reconsider"]["delegate"],
    )
    if a["version"] == "committee-3":
        route["assess"] = "CIO"
        if reviews["assess"]["follow_up"] != "proceed":
            route["follow_up"] = reviews["assess"]["follow_up"]
    route.update(
        portfolio="Portfolio",
        risk="Risk",
        audit="Audit",
        compliance="Compliance",
        decision="CIO",
        report="Reporting",
    )
    require(
        list(route.items()) == [(t["stage"], t["agent"]) for t in trace["tasks"]],
        "Unexpected delegation",
    )
    if not a["vetoes"]:
        require(a["decision"] == reviews["decision"], "Decision changed")
    require(set(reviews) == set(route) - {"report"}, "Incomplete review")
    parent = None
    calls = 0
    responses = 0
    for t in trace["tasks"]:
        require(t["parent"] == parent and t["state"] == "done", "Broken checkpoint")
        parent = t["id"]
        events = [e for e in trace["events"] if e["task"] == parent]

        def details(kind, events=events):
            return [e["detail"] for e in events if e["type"] == kind]

        result = t["result"]
        require(details("completed") == [result], "Missing task completion")
        require(
            details("delegated")
            == [
                {
                    "from": t["parent"],
                    "to": t["agent"],
                    "stage": t["stage"],
                    "request": t["request"],
                }
            ],
            "Handoff mismatch",
        )
        if t["stage"] == "report":
            require(result["conclusion"] == a["summary"], "Summary altered")
            require(
                details("draft") == [{"sha256": digest(a), "vetoes": a["vetoes"]}],
                "Draft event mismatch",
            )
        else:
            require(reviews[t["stage"]] == result, "Review altered")
        outputs = details("model_response")
        receipts = [u for u in trace["usage"] if u["task"] == parent]
        require(
            outputs
            and len(receipts)
            == len(details("reserved"))
            == len(details("model_request")),
            "Incomplete model trail",
        )
        require(len(outputs) == sum(u["settled"] for u in receipts), "Missing receipt")
        for receipt, reserved in zip(receipts, details("reserved"), strict=True):
            require(reserved["id"] == receipt["id"], "Reservation mismatch")
            if receipt["settled"]:
                require(
                    {
                        "id": receipt["id"],
                        "input": receipt["inputs"],
                        "output": receipt["outputs"],
                        "micro_usd": receipt["amount"],
                    }
                    in details("usage"),
                    "Usage mismatch",
                )
        responses += len(outputs)
        actual = {
            k: v
            for k, v in result.items()
            if k not in {"source", "evidence_hash", "vetoes"}
        }
        if result.get("vetoes"):
            require(actual["stance"] == "insufficient evidence", "Veto override")
            actual["stance"] = outputs[-1]["stance"]
        require(actual == outputs[-1], "Model output mismatch")
        if t["agent"] != "CIO":
            name = result["source"]
            require(
                name in ROLES[t["agent"]][1]
                and digest(metrics[name]) == result["evidence_hash"],
                "Unauthorized tool or bad digest",
            )
            require(
                details("tool_call")[-1]["name"] == name
                and details("tool_result")[-1]
                == {"name": name, "value": metrics[name]},
                "Tool mismatch",
            )
            if len(ROLES[t["agent"]][1]) > 1 and t["stage"] != "supplement":
                require(outputs[-2] == {"tool": name}, "Tool selection mismatch")
            calls += len(details("tool_call"))
    for role in ("risk", "audit", "compliance"):
        require(
            reviews[role]["decision"] == "pass" or role + " veto" in a["vetoes"],
            "Unenforced review",
        )
    require(
        not a["vetoes"] or a["decision"]["stance"] == "insufficient evidence",
        "Vetoed stance",
    )
    return {
        "artifact_hash": digest(a),
        "tasks": len(route),
        "events": len(trace["events"]),
        "model_responses": responses,
        "tool_calls": calls,
        "unsettled": sum(not u["settled"] for u in trace["usage"]),
        "micro_usd_including_reservations": sum(u["amount"] for u in trace["usage"]),
        "review_issues": review_issues(a, p),
    }
