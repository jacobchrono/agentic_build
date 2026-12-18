from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, allow_inf_nan=False
    )


class Settings(Strict):
    cutoff: AwareDatetime
    sessions: int = Field(default=252, gt=1)
    stale_days: int = Field(default=5, ge=0)
    weights: dict[str, list[float]] = {
        "Institutional": [0.25, 0.25, 0.15, 0.15, 0.10, 0.05, 0.05],
        "Beginner": [0.30, 0.15, 0.25, 0.15, 0.05, 0.0, 0.10],
        "Aggressive": [0.15, 0.15, 0.10, 0.25, 0.20, 0.10, 0.05],
    }
    scenarios: dict[str, float] = {"Bear": -0.04, "Base": 0.04, "Bull": 0.09}
    wacc: float = Field(default=0.10, gt=0)
    terminal: float = 0.02


class TaskEnvelope(Strict):
    run_id: str
    task_id: str
    agent_id: str
    as_of_utc: AwareDatetime
    data_snapshot_id: str
    required_evidence_ids: list[str]
    budget: Literal[0] = 0
    attempt: Literal[1] = 1


class ResearchClaim(Strict):
    id: str
    issuer_id: str
    text: str
    kind: Literal["REPORTED", "CALCULATED", "ESTIMATE", "ASSUMPTION", "OPINION"]
    evidence_ids: list[str] = Field(min_length=1)
    as_of: AwareDatetime
    reviewer_status: str = "DRAFT"


class AgentResult(Strict):
    task_id: str
    state: Literal["SUCCEEDED", "BLOCKED"]
    observations: list[ResearchClaim]
    cost: Literal[0] = 0
    prompt_version: str = "v1"
    model_id: str = "offline"


class Evidence(Strict):
    id: str
    source_id: Literal["SYNTHETIC"]
    document_hash: str
    fact_ids: list[str]
    locator: str


class ReviewDecision(Strict):
    reviewer_role: str
    artifact_hash: str
    decision: Literal["PASS", "REVISE", "BLOCK"]
    reason_codes: list[str]
    reviewer_id: str
    timestamp: AwareDatetime
