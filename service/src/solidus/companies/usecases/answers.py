from datetime import UTC, datetime

from solidus.kernel.facade import Job


def moment(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(UTC).isoformat()


def job_answer(job: Job) -> dict:
    return {
        "id": job.id,
        "kind": job.kind,
        "company": job.company,
        "status": job.status,
        "progress": job.progress,
        "error": job.error,
        "created_at": moment(job.created_at),
        "started_at": moment(job.started_at),
        "finished_at": moment(job.finished_at),
    }
