from collections.abc import Sequence
from dataclasses import dataclass

from solidus.collection.ports.facade import Storage
from solidus.jobs.ports.facade import JobRequests
from solidus.runs.ports.facade import AgentDefinitions, AgentRunner, Run, RunKind, RunStatus, RunStore, UnknownRun


@dataclass(frozen=True)
class RunPorts:
    runs: RunStore
    storage: Storage
    jobs: JobRequests
    kinds: Sequence[RunKind]
    budget_limit_usd: float
    agent_auth: str


@dataclass(frozen=True)
class TaskPorts:
    runs: RunStore
    runner: AgentRunner
    definitions: AgentDefinitions


def require_run(runs: RunStore, run_id: int) -> Run:
    run = runs.get(run_id)
    if run is None:
        raise UnknownRun(run_id)
    return run


def end_run(runs: RunStore, run_id: int, status: RunStatus, error: str | None = None, result: str | None = None,
            conversation: str | None = None) -> None:
    # The event comes first: a reader that sees the run ended must find its last event stored
    runs.add_event(run_id, None, "run_finished", {"outcome": status, "error": error})
    runs.finish(run_id, status, error, result, conversation)
