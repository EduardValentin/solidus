import threading
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from fakes import (
    Fail,
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
    Spend,
)
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company, Job
from solidus.run_plans.engine.facade import (
    AgentStep,
    EnginePorts,
    PlanDefaults,
    RunEngine,
    ServiceStep,
    Step,
    StepResult,
)
from solidus.runs.ports.facade import AgentDefinition, AgentResult, ModelUsage, Run, RunStep
from solidus.runs.usecases.facade import RunPorts, RunService

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
AGENTS = tuple(AgentDefinition(name, "Works.", "You work.", (), "small", "low", False)
               for name in ("writer", "reader", "checker"))
SMALL = ModelUsage("small-model", 10, 20, 30, 40)
LARGE = ModelUsage("large-model", 1, 2, 3, 4)
SECONDS = 5

Steps = Callable[[Mapping[str, object], Mapping[str, StepResult]], Sequence[Step]]


class Plan(PlanDefaults):
    kind = "planned"
    default_budget_usd = 2.0

    def __init__(self, steps: Steps) -> None:
        self.steps = steps


def fixed(*steps: Step) -> Plan:
    return Plan(lambda request, done: [step for step in steps if step.key not in done])


class Runner:
    """Answers every task with what `play` returns."""

    def __init__(self, play: Callable[..., AgentResult]) -> None:
        self.run = play


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + SECONDS
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.001)


@dataclass
class World:
    plan: Plan = field(default_factory=fixed)
    runs: InMemoryRunStore = field(default_factory=InMemoryRunStore)
    storage: InMemoryStorage = field(default_factory=InMemoryStorage)
    jobs: InMemoryJobQueue = field(default_factory=InMemoryJobQueue)
    runner: object = field(default_factory=FakeAgentRunner)
    parallel_steps: int = 3

    @property
    def service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))

    @property
    def lane(self) -> JobRunner:
        engine = RunEngine(EnginePorts(self.runs, self.runner, FakeAgentDefinitions(*AGENTS), self.parallel_steps),
                           {self.plan.kind: self.plan})
        return JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted)

    def start(self, budget_usd: float | None = None, **request) -> int:
        return self.service.start_run(kind="planned", company="ACME", request=request, budget_usd=budget_usd)["id"]

    def work(self) -> tuple[Run, Job]:
        """Works the newest run, which waits, and answers with it and its job."""
        assert self.lane.work_next()
        run = self.runs.list(None, None, False, 1, 0)[0][0]
        return run, self.jobs.get(run.job_id)

    def steps(self, run_id: int = 1) -> dict[str, RunStep]:
        return {step.key: step for step in self.runs.steps(run_id)}

    def statuses(self, run_id: int = 1) -> dict[str, str]:
        return {key: step.status for key, step in self.steps(run_id).items()}

    def events(self, step: str | None = None, run_id: int = 1) -> list[tuple[str, Mapping[str, object]]]:
        return [(event.kind, event.payload) for event in self.runs.events(run_id, 0, 500)[0] if event.step == step]


@pytest.fixture
def world() -> World:
    world = World()
    with closing(world.storage.open()) as store:
        store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
        store.mark_loaded("ACME", NOW)
    return world


class TestRunningAPlan:
    def test_steps_run_after_what_they_wait_for(self, world):
        ran = []
        world.plan = fixed(ServiceStep("last", lambda: ran.append("last"), after=("one", "two")),
                           ServiceStep("two", lambda: ran.append("two"), after=("one",)),
                           ServiceStep("one", lambda: ran.append("one")))
        world.start()

        run, job = world.work()

        assert ran == ["one", "two", "last"]
        assert (run.status, run.error, job.status) == ("completed", None, "done")
        assert [(step.key, step.position, step.status) for step in world.runs.steps(run.id)] == [
            ("last", 0, "done"), ("two", 1, "done"), ("one", 2, "done")]

    def test_independent_steps_run_together_at_most_three_at_once(self, world):
        together = threading.Barrier(3, action=lambda: seen.append(world.statuses()))
        seen, at_the_fourth = [], []
        world.plan = fixed(*(ServiceStep(key, lambda: together.wait(SECONDS) and None) for key in ("a", "b", "c")),
                           ServiceStep("d", lambda: at_the_fourth.append(world.statuses())))
        world.start()

        run, _ = world.work()

        assert run.status == "completed"
        assert seen == [{"a": "running", "b": "running", "c": "running", "d": "waiting"}]
        assert "done" in at_the_fourth[0].values()

    def test_the_number_of_steps_at_once_is_what_the_engine_is_given(self, world):
        seen = []
        world.parallel_steps = 1
        world.plan = fixed(*(ServiceStep(key, lambda: seen.append(list(world.statuses().values()).count("running")))
                             for key in ("a", "b", "c")))
        world.start()

        world.work()

        assert seen == [1, 1, 1]

    def test_a_failed_step_fails_the_run_and_keeps_what_was_done(self, world):
        def play(task, on_event, cancelled):
            if task.agent == "writer":
                return AgentResult("", "failed", "the limit is reached", (SMALL,), 0.1, None)
            wait_until(lambda: world.statuses()["write"] == "failed")
            return AgentResult("Read.", "completed", None, (LARGE,), 0.2, "conversation-1")

        world.runner = Runner(play)
        world.plan = fixed(ServiceStep("first", lambda: "Ready."),
                           AgentStep("write", "writer", "Write.", after=("first",)),
                           AgentStep("read", "reader", "Read.", after=("first",)),
                           ServiceStep("last", lambda: "Never.", after=("read",)))
        world.start()

        run, job = world.work()

        assert (run.status, run.error) == ("failed", "step write failed: the limit is reached")
        assert (job.status, job.error) == ("failed", run.error)
        assert world.statuses() == {"first": "done", "write": "failed", "read": "done", "last": "waiting"}
        steps = world.steps()
        assert (steps["first"].text, steps["read"].text) == ("Ready.", "Read.")
        assert (steps["write"].outcome, steps["write"].error) == ("failed", "the limit is reached")
        assert (run.result, run.conversation) == ("Read.", "conversation-1")

    def test_a_service_step_runs_its_action_and_uses_no_agent(self, world):
        world.plan = fixed(ServiceStep("count", lambda: "3 gaps", label="Counting the gaps"))
        world.start()

        run, _ = world.work()

        assert world.runner.tasks == []
        assert (run.status, run.result, run.usage, run.estimated_usd, run.conversation) == (
            "completed", "3 gaps", (), 0.0, None)
        [step] = world.runs.steps(run.id)
        assert (step.label, step.agent, step.outcome, step.text, step.attempts) == (
            "Counting the gaps", None, "completed", "3 gaps", 1)
        assert world.events("count") == [
            ("step_started", {"agent": None, "label": "Counting the gaps"}),
            ("step_finished", {"outcome": "completed", "error": None, "estimated_usd": 0.0})]

    def test_an_action_that_raises_fails_its_step_with_the_text(self, world):
        def refuse():
            raise ValueError("no company to count")

        world.plan = fixed(ServiceStep("count", refuse))
        world.start()

        run, _ = world.work()

        assert (run.status, run.error, run.result) == ("failed", "step count failed: no company to count", None)
        assert world.steps()["count"].error == "no company to count"
        assert world.events("count")[-1] == (
            "step_finished", {"outcome": "failed", "error": "no company to count", "estimated_usd": 0.0})

    def test_a_runner_that_breaks_fails_its_step(self, world):
        def play(*_):
            raise RuntimeError("boom")

        world.runner = Runner(play)
        world.plan = fixed(AgentStep("write", "writer", "Write."))
        world.start()

        run, _ = world.work()

        assert run.error == "step write failed: internal error: RuntimeError: boom"
        assert world.steps()["write"].status == "failed"
        assert world.events("write")[-1][0] == "step_finished"

    def test_the_plan_is_given_the_request_with_the_company(self, world):
        asked = []

        def steps(request, done):
            asked.append((dict(request), dict(done)))
            return [] if done else [AgentStep("write", "writer", f"Write about {request['company']}.", label="Writing")]

        world.runner = FakeAgentRunner(Say("Written."), Spend(SMALL, 0.1))
        world.plan = Plan(steps)
        run_id = world.start(topic="risk")

        run, _ = world.work()

        request = {"topic": "risk", "company": "ACME"}
        assert asked == [(request, {}), (request, {"write": StepResult("Written.", (), AgentResult(
            "Written.", "completed", None, (SMALL,), 0.1, "conversation-1"))})]
        assert [task.input for task in world.runner.tasks] == ["Write about ACME."]
        assert world.events("write")[0] == ("step_started", {"agent": "writer", "label": "Writing"})
        assert (run.id, run.request, run.result, run.conversation) == (
            run_id, {"topic": "risk"}, "Written.", "conversation-1")

    def test_a_waiting_steps_input_is_the_one_of_the_latest_answer(self, world):
        def steps(request, done):
            return [step for step in (
                ServiceStep("count", lambda: "3 gaps"),
                AgentStep("write", "writer", f"Counted: {done['count'].text if 'count' in done else '?'}", ("count",)),
            ) if step.key not in done]

        world.plan = Plan(steps)
        world.start()

        world.work()

        assert [task.input for task in world.runner.tasks] == ["Counted: 3 gaps"]

    def test_a_step_goes_on_waiting_for_a_working_step_the_plan_no_longer_returns(self, world):
        first_done, statuses = threading.Event(), []

        def steps(request, done):
            if "quick" in done:
                first_done.set()
                return [] if "summary" in done else [ServiceStep("summary", lambda: statuses.append(world.statuses()))]
            return [ServiceStep("quick", lambda: None),
                    ServiceStep("slow", lambda: first_done.wait(SECONDS) and None),
                    ServiceStep("summary", lambda: None, after=("quick", "slow"))]

        world.plan = Plan(steps)
        world.start()

        run, _ = world.work()

        assert run.status == "completed"
        assert statuses == [{"quick": "done", "slow": "done", "summary": "running"}]

    def test_a_step_waiting_for_an_unknown_step_fails_the_run(self, world):
        world.plan = fixed(ServiceStep("one", lambda: "Never."), ServiceStep("two", lambda: None, after=("zero",)))
        world.start()

        run, job = world.work()

        assert (run.status, run.error) == (
            "failed", "the plan returned step two, which waits for zero, a step it never returned")
        assert (job.status, job.error, world.statuses()) == ("failed", run.error, {})

    def test_steps_that_wait_for_each_other_fail_the_run(self, world):
        world.plan = fixed(ServiceStep("a", lambda: None, after=("b",)), ServiceStep("b", lambda: None, after=("a",)))
        world.start()

        run, _ = world.work()

        assert (run.status, run.error) == ("failed", "the plan returned steps that wait for each other: a, b")

    def test_a_plan_that_breaks_fails_the_run_and_its_job(self, world):
        world.plan = Plan(lambda request, done: request["missing"])
        world.start()

        run, job = world.work()

        assert (run.status, run.error) == ("failed", "internal error: KeyError: 'missing'")
        assert (job.status, job.error) == ("failed", run.error)
        assert world.events()[-1] == ("run_finished", {"outcome": "failed", "error": run.error})

    def test_a_plan_with_nothing_to_do_completes(self, world):
        world.start()

        run, _ = world.work()

        assert (run.status, run.result, world.steps()) == ("completed", None, {})
        assert [kind for kind, _ in world.events()] == ["run_started", "run_finished"]
