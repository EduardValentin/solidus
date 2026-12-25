from typing import Any

from pydantic import BaseModel, Field

from solidus.interfaces.wire.facade import descriptions
from solidus.runs.ports.facade import Outcome, RunStatus, StepStatus


class RunStart(BaseModel):
    kind: str = Field(description=descriptions.RUN_KIND)
    company: str = Field(description=descriptions.COMPANY)
    request: dict[str, Any] = Field(description=descriptions.RUN_REQUEST)
    budget_usd: float | None = Field(None, description=descriptions.RUN_BUDGET)


class ModelUsageAnswer(BaseModel):
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int


class RunContinue(BaseModel):
    budget_usd: float | None = Field(None, description=descriptions.RUN_FURTHER_BUDGET)


class RunStepAnswer(BaseModel):
    key: str
    label: str
    agent: str | None
    status: StepStatus
    outcome: Outcome | None
    error: str | None
    findings: list[str]
    usage: list[ModelUsageAnswer]
    estimated_usd: float
    attempts: int
    started_at: str | None
    finished_at: str | None


class Run(BaseModel):
    id: int
    kind: str
    company: str
    request: dict[str, Any]
    status: RunStatus
    status_label: str
    error: str | None
    result: str | None
    conversation: str | None
    budget_usd: float
    estimated_usd: float
    estimate_note: str
    usage: list[ModelUsageAnswer]
    steps: list[RunStepAnswer]
    cancel_requested: bool
    created_at: str
    started_at: str | None
    finished_at: str | None
    last_event: int


class RunList(BaseModel):
    runs: list[Run]
    more: int


class RunKindAnswer(BaseModel):
    kind: str
    default_budget_usd: float


class RunKindList(BaseModel):
    kinds: list[RunKindAnswer]
    budget_limit_usd: float


class RunEvent(BaseModel):
    run_id: int
    seq: int
    at: str
    step: str | None
    kind: str
    payload: dict[str, Any]


class RunEventList(BaseModel):
    events: list[RunEvent]
    more: int
