from dataclasses import asdict
from datetime import UTC, datetime

from solidus.runs.ports.facade import Run, RunEvent, RunStatus, RunStep, RunStore

STATUS_LABELS: dict[RunStatus, str] = {
    "queued": "waiting",
    "running": "working",
    "completed": "done",
    "failed": "failed",
    "cancelled": "cancelled",
    "budget_reached": "budget reached",
}
ESTIMATE_NOTES = {
    "subscription": "estimated at API list prices; the subscription is not charged per run",
    "api_key": "estimated at API list prices; not a bill",
}


def run_answer(runs: RunStore, run: Run, agent_auth: str) -> dict:
    return {
        "id": run.id,
        "kind": run.kind,
        "company": run.company,
        "request": dict(run.request),
        "status": run.status,
        "status_label": STATUS_LABELS[run.status],
        "error": run.error,
        "result": run.result,
        "conversation": run.conversation,
        "budget_usd": run.budget_usd,
        "estimated_usd": run.estimated_usd,
        "estimate_note": ESTIMATE_NOTES[agent_auth],
        "usage": [asdict(each) for each in run.usage],
        "steps": [_step_answer(step) for step in runs.steps(run.id)],
        "cancel_requested": run.cancel_requested,
        "created_at": _moment(run.created_at),
        "started_at": _moment(run.started_at),
        "finished_at": _moment(run.finished_at),
        "last_event": _last_event(runs, run.id),
    }


def _step_answer(step: RunStep) -> dict:
    return {
        "key": step.key,
        "label": step.label,
        "agent": step.agent,
        "status": step.status,
        "outcome": step.outcome,
        "error": step.error,
        "findings": list(step.findings),
        "usage": [asdict(each) for each in step.usage],
        "estimated_usd": step.estimated_usd,
        "attempts": step.attempts,
        "started_at": _moment(step.started_at),
        "finished_at": _moment(step.finished_at),
    }


def event_answer(event: RunEvent) -> dict:
    return {
        "run_id": event.run_id,
        "seq": event.seq,
        "at": _moment(event.at),
        "step": event.step,
        "kind": event.kind,
        "payload": dict(event.payload),
    }


def _last_event(runs: RunStore, run_id: int) -> int:
    first, more = runs.events(run_id, 0, 1)
    return len(first) + more


def _moment(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(UTC).isoformat()
