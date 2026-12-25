from collections.abc import Callable
from datetime import UTC

from solidus.threads.ports.facade import Message
from solidus.threads.usecases.groups import Group

STATES = {"queued": "waiting", "running": "working", "completed": "done", "failed": "failed",
          "cancelled": "cancelled", "budget_reached": "budget_reached"}


def is_being_written(run: dict) -> bool:
    return run["status"] in ("queued", "running")


def is_answered(run: dict) -> bool:
    if run["status"] == "budget_reached":
        return bool((run["result"] or "").strip())
    return run["status"] == "completed"


def reply_text(run: dict) -> str | None:
    return None if is_being_written(run) else run["result"]


def message_answer(message: Message, run: dict, started_runs: list[dict]) -> dict:
    return {
        "id": message.id,
        "text": message.text,
        "sent_at": _sent_at(message),
        "reply": {
            "run_id": message.run_id,
            "state": STATES[run["status"]],
            "text": reply_text(run),
            "error": run["error"],
            "started_runs": started_runs,
        },
    }


def group_answer(group: Group, run_of: Callable[[int], dict], runs_started_by: Callable[[int], list[dict]]) -> dict:
    return {
        "question_id": group.question.id,
        "question": group.question.text,
        "last_activity": _sent_at(group.last_sent),
        "follow_ups": len(group.messages) - 1,
        "state": STATES[run_of(group.newest.run_id)["status"]],
        "can_follow_up": any(is_answered(run_of(message.run_id)) for message in group.messages),
        "messages": [message_answer(message, run_of(message.run_id), runs_started_by(message.run_id))
                     for message in group.messages],
    }


def _sent_at(message: Message) -> str:
    return message.sent_at.astimezone(UTC).isoformat()
