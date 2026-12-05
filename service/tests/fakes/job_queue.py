import copy
import threading
from collections.abc import Callable, Collection, Mapping
from dataclasses import replace
from datetime import UTC, datetime

from solidus.kernel.facade import Job, JobKind, JobStatus, WAITING_STATUSES


def _utc_now() -> datetime:
    return datetime.now(UTC)


class InMemoryJobQueue:
    def __init__(self, now: Callable[[], datetime] = _utc_now) -> None:
        self._now = now
        self._jobs: dict[int, Job] = {}
        self._lock = threading.Lock()

    def enqueue(self, kind: JobKind, company: str, payload: Mapping[str, object]) -> Job:
        with self._lock:
            return self._add(kind, company, payload)

    def enqueue_unless_waiting(self, kind: JobKind, company: str, payload: Mapping[str, object]) -> Job:
        with self._lock:
            waiting = [job for job in self._waiting(company) if job.kind == kind]
            return waiting[0] if waiting else self._add(kind, company, payload)

    def get(self, job_id: int) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def waiting(self, company: str) -> list[Job]:
        with self._lock:
            return self._waiting(company)

    def claim(self, kinds: Collection[JobKind]) -> Job | None:
        with self._lock:
            queued = [job for job in self._jobs.values() if job.status == "queued" and job.kind in kinds]
            if not queued:
                return None
            return self._store(replace(queued[0], status="running", started_at=self._now()))

    def note(self, job_id: int, progress: str) -> None:
        with self._lock:
            running = self._running(job_id)
            if running is not None:
                self._store(replace(running, progress=progress))

    def finish(self, job_id: int, status: JobStatus, error: str | None = None) -> None:
        with self._lock:
            running = self._running(job_id)
            if running is not None:
                self._store(replace(running, status=status, error=error, finished_at=self._now()))

    def fail_running(self, error: str) -> list[Job]:
        with self._lock:
            running = [job for job in self._jobs.values() if job.status == "running"]
            finished_at = self._now() if running else None
            return [self._store(replace(job, status="failed", error=error, finished_at=finished_at))
                    for job in running]

    def _add(self, kind: JobKind, company: str, payload: Mapping[str, object]) -> Job:
        job = Job(len(self._jobs) + 1, kind, company, copy.deepcopy(dict(payload)), "queued", None, None,
                  self._now(), None, None)
        return self._store(job)

    def _store(self, job: Job) -> Job:
        self._jobs[job.id] = job
        return job

    def _waiting(self, company: str) -> list[Job]:
        return [job for job in self._jobs.values() if job.company == company and job.status in WAITING_STATUSES]

    def _running(self, job_id: int) -> Job | None:
        job = self._jobs.get(job_id)
        return job if job is not None and job.status == "running" else None
