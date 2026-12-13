"""Fixed offline DAG. No retrieved text or model can dispatch tools."""

import sqlite3

from .contracts import AgentResult, Evidence, ResearchClaim, TaskEnvelope

ROLES = {
    "Analyst": "Describe observed cash generation",
    "CIO": "Set provisional stance",
    "Challenge": "Identify downside",
    "Risk": "Check breadth",
    "Audit": "Verify claim links",
}
LIMITS = {"Institutional": (30, 0.05), "Beginner": (20, 0.05), "Aggressive": (15, 0.08)}


def verify(claims, ledger, sid):
    for claim in claims:
        for key in claim.evidence_ids:
            if (
                key not in ledger
                or ledger[key].document_hash != sid
                or claim.issuer_id not in ledger[key].fact_ids
            ):
                raise PermissionError("unsupported claim")


def review(frame, sid, settings, path, run_id):
    ledger = {
        r.evidence: Evidence(
            id=r.evidence,
            source_id="SYNTHETIC",
            document_hash=sid,
            fact_ids=[r.issuer, r.security],
            locator="Universe_Screener/" + r.security,
        )
        for r in frame.itertuples()
    }
    claims = []
    tasks = []
    with sqlite3.connect(path) as conn:
        conn.execute(
            "create table if not exists task_run(id text primary key,envelope text,result text)"
        )
        for role, mandate in ROLES.items():
            task = TaskEnvelope(
                run_id=run_id,
                task_id=run_id + "-" + role,
                agent_id=role,
                as_of_utc=settings.cutoff,
                data_snapshot_id=sid,
                required_evidence_ids=list(ledger),
            )
            observations = []
            for row in frame.itertuples():
                if role == "Analyst":
                    kind, text = (
                        "CALCULATED",
                        f"Trailing free cash flow was ${row.fcf:,.2f} million on revenue of ${row.revenue:,.2f} million.",
                    )
                elif role == "CIO":
                    kind, text = (
                        "OPINION",
                        "Watch cash conversion next quarter. A decline in operating cash flow relative to sales would weaken the case.",
                    )
                elif role == "Challenge":
                    kind, text = (
                        "ESTIMATE",
                        f"The bear case implies ${row.Bear:.2f} per share versus ${row.price:.2f} at cutoff. Higher capital spending could further reduce cash flow.",
                    )
                else:
                    continue
                observations.append(
                    ResearchClaim(
                        id=role + "-" + row.security,
                        issuer_id=row.issuer,
                        kind=kind,
                        text=text,
                        evidence_ids=[row.evidence],
                        as_of=settings.cutoff,
                    )
                )
            if role == "Audit":
                verify(claims, ledger, sid)
            blocked = role == "Risk" and any(
                len(frame) < m or len(frame) * c < 1 for m, c in LIMITS.values()
            )
            result = AgentResult(
                task_id=task.task_id,
                state="BLOCKED" if blocked else "SUCCEEDED",
                observations=observations,
            )
            conn.execute(
                "insert or ignore into task_run values(?,?,?)",
                (task.task_id, task.model_dump_json(), result.model_dump_json()),
            )
            tasks.append((role, result.state, mandate))
            claims.extend(observations)
    return claims, ledger, tasks
