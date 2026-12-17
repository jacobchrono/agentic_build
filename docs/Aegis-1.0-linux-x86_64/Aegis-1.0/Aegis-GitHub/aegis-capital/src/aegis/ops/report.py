"""Private plain-text rendering. Preserve model replies separately in the trace."""

from .verification import verify


def printable(trace):
    proof = verify(trace)
    a, p = trace["artifact"], trace["evidence"]
    issues = list(proof["review_issues"])
    if proof["unsettled"]:
        issues.append("Unsettled model usage")
    status = (
        "Blocked"
        if issues
        else "Human review recorded"
        if trace["state"] == "reviewed"
        else "Awaiting review"
    )
    q = p["quarters"][-1]
    t = p["ttm"]

    def usd(number):
        return "unavailable" if number is None else f"USD {number:,.2f}"

    lines = [
        "AEGIS CAPITAL INTELLIGENCE   /   PRIVATE RESEARCH",
        f"{a['symbol']}   |   {a['kind'].title()}   |   {status}",
        f"Evidence as of {a['as_of']}",
        f"Run {trace['id']}   |   {trace['provider']} / {trace['model']}",
        "",
        "REVIEW",
        "No actionable recommendation." if issues else "Private draft only.",
        *[f"- {reason}" for reason in issues],
        "",
        "REPORTED FINANCIALS",
        f"Quarter ended {q['end']}   |   Filed {q['filed']}   |   {q['id']}",
        f"Quarterly revenue    {usd(q.get('sales'))}",
        f"Quarterly profit     {usd(q.get('profit'))}",
        f"Trailing revenue     {usd(t.get('sales'))}",
        f"Trailing profit      {usd(t.get('profit'))}",
        f"Trailing free cash flow    {usd(t.get('fcf'))}",
        "",
        "VALUATION SENSITIVITY",
        f"Ten-year Treasury   {p['ten_year']}% on {p['yield_date']}",
    ]
    if p["price"]:
        price = p["price"]
        lines.extend(
            [
                f"{price['source']}   {usd(price['close'])} on {price['date']}",
                f"Price SHA-256   {price['sha256']}",
            ]
        )
    v = a["metrics"]["valuation"]
    if v["available"]:
        lines.extend(
            [
                f"Cover shares   {p['shares']['value']:,} on {p['shares']['date']}",
                f"Stress   {usd(v['stress_usd'])}    Base   {usd(v['base_usd'])}    Upside   {usd(v['upside_usd'])}",
                "Illustrative USD per share. Capitalize trailing free cash flow per share",
                "at the Treasury yield plus two percentage points, assuming zero growth.",
                "Stress uses 80% of cash flow and adds a point to the required yield.",
                "Upside uses 110% of cash flow and subtracts a point. No split adjustments.",
            ]
        )
    else:
        lines.append("Unavailable. No implied target.")
    lines.extend(["", "COMMITTEE RECORD"])
    for task in trace["tasks"]:
        stage = task["stage"]
        row = task["result"]
        source = row.get("source", "committee handoffs")
        lines.append(f"{task['agent']} / {stage}    [{source}]")
        if a["version"] == "committee-4":
            flagged = stage in a["research"]["flags"]
            if row.get("disagrees_with") and not flagged:
                lines.append("Disagrees with   " + ", ".join(row["disagrees_with"]))
            if flagged:
                lines.append("Unsupported entry withheld. Review the private trace.")
                continue
            ref = row.get("citation")
            if ref:
                lines.append(
                    f"{ref['kind'].title()}   {ref['evidence_id']} = {ref['value']}"
                )
            if "interpretation" in row:
                lines.append("Interpretation   " + row["interpretation"])
            if stage == "revision":
                lines.append("Change   " + " ".join(row["changed"].split()))
                lines.append(
                    "Justification   " + " ".join(row["justification"].split())
                )
        if "decision" in row:
            lines.append("Control outcome   " + row["decision"])
        if f"Unverified numerical claim in {stage}" in issues or (
            stage == "report" and "Unverified numerical claim in summary" in issues
        ):
            lines.append("Model text withheld. Review the raw trace.")
        elif not issues or stage in (
            "challenge",
            "reconsider",
            "revision",
            "assess",
            "risk",
            "audit",
            "compliance",
        ):
            for field in (
                "question",
                "conclusion",
                "rationale",
                "reason",
                "thesis",
                "invalidation",
            ):
                if row.get(field):
                    lines.append(
                        "Unverified model text   " + " ".join(row[field].split())
                    )
    lines.extend(["", "SOURCE RECORD"])
    for name, ref in p["sources"].items():
        lines.extend(
            [
                name + "   " + ref["url"],
                ref["retrieved"] + "   SHA-256 " + ref["sha256"],
            ]
        )
    lines.extend(
        [
            "",
            f"Artifact SHA-256   {proof['artifact_hash']}",
            f"{proof['events']} events   |   {proof['tool_calls']} tool calls   |   {proof['model_responses']} model responses",
            a["warning"],
        ]
    )
    return "\n".join(lines) + "\n"
