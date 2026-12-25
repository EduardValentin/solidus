from collections.abc import Mapping, Sequence

from solidus.jobs.ports.facade import Note
from solidus.kernel.facade import Job, JobFailed
from solidus.run_plans.engine.engine_ports import EnginePorts
from solidus.run_plans.engine.execution import PlanExecution
from solidus.run_plans.ports.facade import RunPlan
from solidus.runs.ports.facade import ACTIVE_STATUSES
from solidus.runs.usecases.facade import end_run, require_run


class RunEngine:
    """Works the `agent_run` jobs, each from the plan of its run's kind. A job names its run in its payload."""

    def __init__(self, ports: EnginePorts, plans: Mapping[str, RunPlan]) -> None:
        self._ports = ports
        self._runs = ports.runs
        self._plans = plans

    def execute(self, job: Job, note: Note) -> None:
        run_id = job.payload["run_id"]
        self._runs.start(run_id)
        run = require_run(self._runs, run_id)
        if run.status != "running":
            return
        try:
            ending = PlanExecution(self._ports, self._plans[run.kind], run).work()
        except Exception as error:
            self._fail(run_id, f"internal error: {type(error).__name__}: {error}")
            raise
        end_run(self._runs, run_id, ending.status, ending.error, ending.result, ending.conversation)
        if ending.status == "failed":
            raise JobFailed(ending.error)

    def fail_interrupted(self, jobs: Sequence[Job]) -> None:
        for job in jobs:
            if job.kind != "agent_run":
                continue
            run = self._runs.get(job.payload["run_id"])
            if run is not None and run.status in ACTIVE_STATUSES:
                self._fail(run.id, job.error)

    def _fail(self, run_id: int, error: str) -> None:
        self._runs.fail_running_steps(run_id, error)
        end_run(self._runs, run_id, "failed", error)
