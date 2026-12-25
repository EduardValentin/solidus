from collections.abc import Sequence
from dataclasses import dataclass

from solidus.collection.ports.facade import Storage
from solidus.jobs.ports.facade import JobRequests
from solidus.runs.ports.facade import Run, RunKind, RunStore, UnknownRun


@dataclass(frozen=True)
class RunPorts:
    runs: RunStore
    storage: Storage
    jobs: JobRequests
    kinds: Sequence[RunKind]
    budget_limit_usd: float
    agent_auth: str


def require_run(runs: RunStore, run_id: int) -> Run:
    run = runs.get(run_id)
    if run is None:
        raise UnknownRun(run_id)
    return run
