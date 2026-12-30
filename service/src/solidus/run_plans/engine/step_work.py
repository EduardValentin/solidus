from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import partial

from solidus.run_plans.engine.agent_tasks import run_agent_task, TaskRequest
from solidus.run_plans.engine.engine_ports import EnginePorts
from solidus.run_plans.engine.spend import RunSpend
from solidus.run_plans.ports.facade import AgentStep, ServiceStep, Step
from solidus.runs.ports.facade import ModelUsage, Outcome, Run, RunStep
from solidus.runs.usecases.facade import require_run, summed


@dataclass(frozen=True)
class Ended:
    outcome: Outcome
    error: str | None = None
    text: str | None = None
    conversation: str | None = None


def ended_unreported(key: str) -> str:
    return f"step {key} ended without calling report_findings"


class StepWork:
    """Works one step of a run and stores how it ended. The steps of a run call it from several threads."""

    def __init__(self, ports: EnginePorts, run: Run, spend: RunSpend) -> None:
        self._ports = ports
        self._runs = ports.runs
        self._run = run
        self._spend = spend

    def work(self, step: Step) -> None:
        earlier = self._stored(step.key)
        ended = self._ask_agent(step, earlier) if isinstance(step, AgentStep) else self._act(step)
        stored = self._stored(step.key)
        if isinstance(step, AgentStep) and step.must_report and ended.outcome == "completed" and not stored.reported:
            ended = replace(ended, outcome="failed", error=ended_unreported(step.key))
        usage, estimated_usd = _with(earlier, *self._spend.of(step.key))
        self._runs.finish_step(self._run.id, step.key, replace(
            stored,
            status="done" if ended.outcome == "completed" else "failed",
            outcome=ended.outcome,
            error=ended.error,
            text=ended.text or None,
            conversation=ended.conversation,
            usage=usage,
            estimated_usd=estimated_usd,
        ))

    def _stored(self, key: str) -> RunStep:
        [stored] = [each for each in self._runs.steps(self._run.id) if each.key == key]
        return stored

    def _report(self, earlier: RunStep, usage: Sequence[ModelUsage], estimated_usd: float) -> None:
        self._spend.report(earlier.key, usage, estimated_usd)
        self._runs.set_step_usage(self._run.id, earlier.key, *_with(earlier, usage, estimated_usd))

    def _ask_agent(self, step: AgentStep, earlier: RunStep) -> Ended:
        # A previous attempt may already have appended this turn to the transcript.
        resume = earlier.attempts == 1 or step.resume_input is None
        request = TaskRequest(self._run, step.key, step.agent, step.input, step.conversation if resume else None,
                              self._spend.left_usd, step.label or step.key, step.resume_input if resume else None)
        try:
            result = run_agent_task(self._ports, request, self._must_stop, partial(self._report, earlier))
        except Exception as error:
            failure = Ended("failed", f"internal error: {type(error).__name__}: {error}")
            self._add_finished_event(step.key, failure)
            return failure
        stopped_at_budget = result.outcome == "cancelled" and not self._cancel_requested()
        return Ended("budget_reached" if stopped_at_budget else result.outcome, result.error, result.text,
                     result.conversation)

    def _must_stop(self) -> bool:
        return self._spend.at_budget or self._cancel_requested()

    def _cancel_requested(self) -> bool:
        return require_run(self._runs, self._run.id).cancel_requested

    def _act(self, step: ServiceStep) -> Ended:
        self._runs.add_event(self._run.id, step.key, "step_started", {"agent": None, "label": step.label or step.key})
        try:
            ended = Ended("completed", text=step.action())
        except Exception as error:
            ended = Ended("failed", str(error) or type(error).__name__)
        self._add_finished_event(step.key, ended)
        return ended

    def _add_finished_event(self, key: str, ended: Ended) -> None:
        self._runs.add_event(self._run.id, key, "step_finished", {
            "outcome": ended.outcome, "error": ended.error, "estimated_usd": self._spend.of(key)[1]})


def _with(earlier: RunStep, usage: Sequence[ModelUsage], estimated_usd: float) -> tuple[tuple[ModelUsage, ...], float]:
    """The step's use with that of its earlier attempts."""
    return summed([*earlier.usage, *usage]), earlier.estimated_usd + estimated_usd
