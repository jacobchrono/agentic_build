"""Reconcile recorded handoffs and model receipts. This cannot verify opinions."""

from .evidence import evidence_tools, review_issues
from .store import digest


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(trace):
    """Check observable lineage against the frozen packet and the actual task results."""
    from .claims import SUPPLEMENTS, available, choices, cited, needs_follow_up, record
    from .engine import ROLES, blind_context
    from .model import Policy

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
    current = a["version"] == "committee-4"
    require(
        current or a["version"] in {"committee-1", "committee-2", "committee-3"},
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
    if not current and a["version"] != "committee-3" and "quarter" not in a["metrics"]:
        metrics.pop("quarter")
    require(metrics == a["metrics"], "Tool recalculation mismatch")
    reviews = a["reviews"]
    route = {"plan": "CIO", "data": "Data", "analysis": "Fundamentals"}
    request = reviews["analysis"].get("request_evidence", "none")
    combined = current and SUPPLEMENTS.get(request) == reviews["plan"]["specialist"]
    if request != "none" and not combined:
        route["supplement"] = SUPPLEMENTS[request]
    route.update(
        specialist=reviews["plan"]["specialist"],
        challenge="Challenge",
        reconsider="CIO",
        revision=reviews["reconsider"]["delegate"],
    )
    if current or a["version"] == "committee-3":
        route["assess"] = "CIO"
        follow_up = reviews["assess"]["follow_up"]
        if follow_up != "proceed" and (
            not current or needs_follow_up(reviews["assess"], reviews)
        ):
            route["follow_up"] = follow_up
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
    policies = [e["detail"] for e in trace["events"] if e["type"] == "committee_policy"]
    if current:
        require(policies == [a["policy"]], "Policy changed")
        policy = Policy.model_validate(a["policy"])
        require(
            record({**reviews, "report": a["report"]}, metrics) == a["research"],
            "Altered research record",
        )
        require(
            len(route) <= policy.max_tasks and policy.max_revisions == 1,
            "Deliberation limit",
        )
        require(
            sum(u["inputs"] + u["outputs"] for u in trace["usage"] if u["settled"])
            <= policy.max_tokens,
            "Token limit",
        )
    else:
        require(not policies, "Protocol downgrade")
    past = {}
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
            if current:
                require(result == a["report"], "Report citation altered")
                require(
                    details("draft")
                    and events[-1]["at"] - trace["created"] <= policy.max_seconds,
                    "Time limit",
                )
            require(
                details("draft") == [{"sha256": digest(a), "vetoes": a["vetoes"]}],
                "Draft event mismatch",
            )
        else:
            require(reviews[t["stage"]] == result, "Review altered")
        requests = details("model_request")
        if current:
            expected_model = policy.role_models.get(t["agent"], trace["model"])
            expected_provider = policy.role_providers.get(t["agent"], trace["provider"])
            require(
                all(
                    r["model"] == expected_model
                    and r.get("provider", trace["provider"]) == expected_provider
                    for r in requests
                ),
                "Role model mismatch",
            )
            if t["stage"] in ("assess", "decision"):
                require(
                    requests[-1]["input"]["citations"]
                    == list(cited(past, metrics).values()),
                    "CIO citations changed",
                )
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
            allowed = ROLES[t["agent"]][1]
            if current:
                stage = t["stage"]
                if stage != "supplement" and not (stage == "specialist" and combined):
                    allowed = choices(stage, allowed, metrics, past)
                else:
                    require(name == request, "Supplement changed")
                    allowed = (name,)
                require(name in allowed, "Invalid evidence choice")
                refs = list(available(stage, name, metrics, past).values())
                require(
                    requests[-1]["input"]["citations"] == refs
                    and requests[-1]["input"][name] == metrics[name],
                    "Evidence prompt mismatch",
                )
                if stage == "challenge":
                    blind = blind_context(trace)
                    require(
                        t["request"] == {}
                        and requests[-1]["input"]
                        == {**blind, name: metrics[name], "citations": refs},
                        "Challenge was primed",
                    )
                    for r in requests:
                        require(
                            r["input"] == blind
                            or any(
                                r["input"]
                                == {
                                    **blind,
                                    k: metrics[k],
                                    "citations": list(
                                        available(stage, k, metrics, past).values()
                                    ),
                                }
                                for k in allowed
                            ),
                            "Challenge was primed",
                        )
            if len(allowed) > 1 and t["stage"] != "supplement":
                require(outputs[-2] == {"tool": name}, "Tool selection mismatch")
            calls += len(details("tool_call"))
        past[t["stage"]] = result
    if current:
        require(calls <= policy.max_tools, "Tool limit")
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
