from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass

from solidus.run_plans.engine.engine_ports import EnginePorts
from solidus.run_plans.engine.spend import RunSpend
from solidus.run_plans.engine.step_work import ended_unreported, StepWork
from solidus.run_plans.ports.facade import AgentStep, RunPlan, Step, StepResult
from solidus.runs.ports.facade import AgentResult, Run, RunStatus, RunStep
from solidus.runs.usecases.facade import require_run

Done = Mapping[str, StepResult]


@dataclass(frozen=True)
class Ending:
    status: RunStatus
    error: str | None
    result: str | None
    conversation: str | None


class PlanFault(Exception):
    """The plan's answer can never be worked."""


class PlanExecution:
    """Works one run: asks its plan after every step, and starts what may run, until nothing is left to do."""

    def __init__(self, ports: EnginePorts, plan: RunPlan, run: Run) -> None:
        self._runs = ports.runs
        self._parallel_steps = ports.parallel_steps
        self._plan = plan
        self._run = run
        self._request = {**run.request, "company": run.company, "run_created_at": run.created_at}
        self._spend = RunSpend(ports.runs, run)
        self._step_work = StepWork(ports, run, self._spend)
        self._started: set[str] = set()
        self._working: dict[str, Future[None]] = {}
        self._waited_for: dict[str, set[str]] = defaultdict(set)

    def work(self) -> Ending:
        self._runs.add_event(self._run.id, None, "run_started", {})
        try:
            with ThreadPoolExecutor(self._parallel_steps) as pool:
                status, error = self._work_steps(pool)
        except PlanFault as fault:
            status, error = "failed", str(fault)
        stored = self._stored()
        done = _done(stored)
        result = self._plan.result(self._request, done) if done else None
        return Ending(status, error, result or None, _last_conversation(done))

    def _work_steps(self, pool: ThreadPoolExecutor) -> tuple[RunStatus, str | None]:
        while True:
            stored = self._stored()
            failed = self._failed(stored)
            cancelled = require_run(self._runs, self._run.id).cancel_requested
            at_budget = self._at_budget(stored)
            if failed is None:
                done = _done(stored)
                left = self._steps_left(stored, done)
                if not cancelled and not at_budget:
                    self._start_ready(pool, left, done)
            if not self._working:
                break
            self._wait_for_a_step()
        if failed is not None:
            return "failed", _run_error(failed)
        if cancelled and left:
            return "cancelled", None
        return "budget_reached" if at_budget else "completed", None

    def _stored(self) -> list[RunStep]:
        return self._runs.steps(self._run.id)

    def _failed(self, stored: Iterable[RunStep]) -> RunStep | None:
        """The step of this execution that failed first."""
        failed = [step for step in stored if step.key in self._started and step.outcome == "failed"]
        return min(failed, key=lambda step: step.finished_at, default=None)

    def _at_budget(self, stored: Iterable[RunStep]) -> bool:
        return self._spend.at_budget or any(
            step.key in self._started and step.outcome == "budget_reached" for step in stored)

    def _steps_left(self, stored: Sequence[RunStep], done: Done) -> list[Step]:
        left = [step for step in self._plan.steps(self._request, done) if step.key not in done]
        before = {step.key for step in stored}
        for step in left:
            for other in step.after:
                if other not in before | {each.key for each in left}:
                    raise PlanFault(f"the plan returned step {step.key}, which waits for {other}, "
                                    "a step it never returned")
        new = [step for step in left if step.key not in before]
        self._runs.add_steps(self._run.id, [
            RunStep(self._run.id, step.key, position, step.label or step.key,
                    step.agent if isinstance(step, AgentStep) else None)
            for position, step in enumerate(new, len(stored))])
        return left

    def _start_ready(self, pool: ThreadPoolExecutor, left: Sequence[Step], done: Done) -> None:
        for step in left:
            self._waited_for[step.key].update(step.after)
        ready = [step for step in left if step.key not in self._started and self._may_start(step, done)]
        if left and not ready and not self._working:
            raise PlanFault(f"the plan returned steps that wait for each other: {', '.join(step.key for step in left)}")
        for step in ready[:self._parallel_steps - len(self._working)]:
            self._started.add(step.key)
            self._runs.start_step(self._run.id, step.key)
            self._working[step.key] = pool.submit(self._step_work.work, step)

    def _may_start(self, step: Step, done: Done) -> bool:
        # A later answer may leave a working step out; what waited for it still does
        return done.keys() >= set(step.after) and self._waited_for[step.key].isdisjoint(self._working)

    def _wait_for_a_step(self) -> None:
        wait(self._working.values(), return_when=FIRST_COMPLETED)
        for key in [key for key, future in self._working.items() if future.done()]:
            self._working.pop(key).result()


def _run_error(failed: RunStep) -> str:
    if failed.error == ended_unreported(failed.key):
        return failed.error
    return f"step {failed.key} failed: {failed.error}"


def _done(stored: Iterable[RunStep]) -> dict[str, StepResult]:
    """The steps that are done, in the order they ended."""
    done = sorted((step for step in stored if step.status == "done"), key=lambda step: step.finished_at)
    return {step.key: StepResult(step.text or "", step.findings, _agent_result(step)) for step in done}


def _agent_result(step: RunStep) -> AgentResult | None:
    if step.agent is None:
        return None
    return AgentResult(step.text or "", "completed", None, step.usage, step.estimated_usd, step.conversation)


def _last_conversation(done: Done) -> str | None:
    conversations = [step.result.conversation for step in done.values() if step.result is not None]
    return conversations[-1] if conversations else None
