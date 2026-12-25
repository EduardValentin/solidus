from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from solidus.runs.ports.agent import ModelUsage

RunStatus = Literal["queued", "running", "completed", "failed", "cancelled", "budget_reached"]
ACTIVE_STATUSES: tuple[RunStatus, ...] = ("queued", "running")
CONTINUABLE_STATUSES: tuple[RunStatus, ...] = ("failed", "cancelled", "budget_reached")
StepStatus = Literal["waiting", "running", "done", "failed"]


@dataclass(frozen=True)
class Run:
    id: int
    kind: str
    company: str
    request: Mapping[str, object]
    status: RunStatus
    error: str | None
    result: str | None
    conversation: str | None
    budget_usd: float
    estimated_usd: float
    usage: tuple[ModelUsage, ...]
    cancel_requested: bool
    job_id: int | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    started_by: int | None = None


@dataclass(frozen=True)
class UsageRow:
    run_id: int
    kind: str
    agent: str | None
    company: str
    status: RunStatus
    usage: tuple[ModelUsage, ...]
    estimated_usd: float
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


@dataclass(frozen=True)
class RunEvent:
    run_id: int
    seq: int
    at: datetime
    step: str | None
    kind: str
    payload: Mapping[str, object]


@dataclass(frozen=True)
class RunStep:
    run_id: int
    key: str
    position: int
    label: str
    agent: str | None
    status: StepStatus = "waiting"
    outcome: str | None = None
    error: str | None = None
    text: str | None = None
    findings: tuple[str, ...] = ()
    conversation: str | None = None
    usage: tuple[ModelUsage, ...] = ()
    estimated_usd: float = 0.0
    attempts: int = 0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    reported: bool = False


class RunStore(Protocol):
    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float,
               started_by: int | None = None) -> Run: ...

    def started_by(self, run_id: int) -> list[Run]:
        """The runs that a tool call of run `run_id` started, oldest first."""

    def attach_job(self, run_id: int, job_id: int) -> None: ...

    def get(self, run_id: int) -> Run | None: ...

    def list(self, company: str | None, kind: str | None, active: bool, limit: int,
             offset: int) -> tuple[list[Run], int]:
        """Newest first; the number is how many more follow this page."""

    def usage_rows(self, company: str | None) -> list[UsageRow]:
        """Every run, newest first; the agent is the one the request names."""

    def start(self, run_id: int) -> None:
        """Moves only a queued run."""

    def finish(self, run_id: int, status: RunStatus, error: str | None, result: str | None,
               conversation: str | None) -> None:
        """Ends the run and stores its `run_finished` event as one change; does nothing once the run has ended."""

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None: ...

    def request_cancel(self, run_id: int) -> None:
        """Changes nothing once the run has ended."""

    def add_event(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent: ...

    def events(self, run_id: int, after: int, limit: int) -> tuple[list[RunEvent], int]:
        """Events numbered above `after`; the number is how many more follow them."""

    def add_steps(self, run_id: int, steps: Sequence[RunStep]) -> None:
        """A key already stored is left alone."""

    def start_step(self, run_id: int, key: str) -> None:
        """Counts an attempt and clears what the one before ended with; usage is kept."""

    def finish_step(self, run_id: int, key: str, finished: RunStep) -> None:
        """Takes status, outcome, error, text, conversation, usage and estimate from `finished`."""

    def set_step_usage(self, run_id: int, key: str, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        """What the step has used so far, all its attempts together."""

    def set_findings(self, run_id: int, key: str, findings: Sequence[str]) -> None:
        """Replaces the findings and marks the step as reported, also when there are none."""

    def steps(self, run_id: int) -> list[RunStep]:
        """In position order."""

    def fail_running_steps(self, run_id: int, error: str) -> None: ...

    def reopen(self, run_id: int, budget_usd: float) -> None:
        """Queues a failed, cancelled or budget-reached run again; its steps and usage are kept."""
