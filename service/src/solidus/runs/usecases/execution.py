from collections.abc import Sequence

from solidus.jobs.ports.facade import Note
from solidus.kernel.facade import Job, JobFailed
from solidus.runs.ports.facade import ACTIVE_STATUSES, AgentResult, ModelUsage, Outcome, Run
from solidus.runs.usecases.agent_tasks import run_agent_task, TaskRequest
from solidus.runs.usecases.run_ports import end_run, require_run, TaskPorts
from solidus.runs.usecases.usage import summed

STEP = "agent"


class RunExecution:
    """Works the `agent_run` jobs. A job names its run in its payload."""

    def __init__(self, ports: TaskPorts) -> None:
        self._ports = ports
        self._runs = ports.runs

    def execute(self, job: Job, note: Note) -> None:
        run_id = job.payload["run_id"]
        self._runs.start(run_id)
        run = require_run(self._runs, run_id)
        if run.status != "running":
            return
        if run.cancel_requested:
            end_run(self._runs, run_id, "cancelled")
            return
        try:
            result = self._work(run)
        except Exception as error:
            end_run(self._runs, run_id, "failed", f"internal error: {type(error).__name__}: {error}")
            raise
        end_run(self._runs, run_id, _outcome(run, result), result.error, result.text or None, result.conversation)
        if result.outcome == "failed":
            raise JobFailed(result.error)

    def fail_interrupted(self, jobs: Sequence[Job]) -> None:
        for job in jobs:
            if job.kind != "agent_run":
                continue
            run = self._runs.get(job.payload["run_id"])
            if run is not None and run.status in ACTIVE_STATUSES:
                end_run(self._runs, run.id, "failed", job.error)

    def _work(self, run: Run) -> AgentResult:
        def store_usage(usage: tuple[ModelUsage, ...], estimated_usd: float) -> None:
            self._runs.set_usage(run.id, summed(usage), estimated_usd)

        self._runs.add_event(run.id, None, "run_started", {})
        request = TaskRequest(run, STEP, run.request["agent"], run.request["input"], run.request.get("conversation"),
                              run.budget_usd, STEP)
        return run_agent_task(self._ports, request, lambda: require_run(self._runs, run.id).cancel_requested,
                              store_usage)


def _outcome(run: Run, result: AgentResult) -> Outcome:
    if result.outcome == "completed" and result.estimated_usd >= run.budget_usd:
        return "budget_reached"
    return result.outcome
