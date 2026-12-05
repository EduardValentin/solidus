from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

JobKind = Literal["load_company", "refresh_company", "agent_run"]
JobStatus = Literal["queued", "running", "done", "failed", "cancelled"]
WAITING_STATUSES: tuple[JobStatus, ...] = ("queued", "running")
COLLECTION_KINDS: tuple[JobKind, ...] = ("load_company", "refresh_company")


class JobFailed(Exception): ...


@dataclass(frozen=True)
class Job:
    id: int
    kind: JobKind
    company: str
    payload: Mapping[str, object]
    status: JobStatus
    progress: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
