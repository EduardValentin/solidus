from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from solidus.runs.ports.agent import ModelUsage

RunStatus = Literal["queued", "running", "completed", "failed", "cancelled", "budget_reached"]
ACTIVE_STATUSES: tuple[RunStatus, ...] = ("queued", "running")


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


class RunStore(Protocol):
    def create(self, kind: str, company: str, request: Mapping[str, object], budget_usd: float) -> Run: ...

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
        """Changes nothing once the run has ended."""

    def set_usage(self, run_id: int, usage: Sequence[ModelUsage], estimated_usd: float) -> None: ...

    def request_cancel(self, run_id: int) -> None:
        """Changes nothing once the run has ended."""

    def add_event(self, run_id: int, step: str | None, kind: str, payload: Mapping[str, object]) -> RunEvent: ...

    def events(self, run_id: int, after: int, limit: int) -> tuple[list[RunEvent], int]:
        """Events numbered above `after`; the number is how many more follow them."""
