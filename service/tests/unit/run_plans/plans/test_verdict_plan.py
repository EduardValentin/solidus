from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime

from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
)
from fakes.verdict_inputs import SETTLED_PROJECTION
import pytest

from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import VerdictPlan
from solidus.runs.ports.facade import AgentDefinition, RunRefused
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

ALFA = "ALFA"
REVIEWERS = ("prose-reviewer", "fact-checker")
DEFINITIONS = tuple(AgentDefinition(name, "Judges.", "You judge.", (), "large", "high", False)
                    for name in ("verdict-analyst", *REVIEWERS))
WRITE = "Company: ALFA\nTask: write"
REVIEW = "Company: ALFA\nTask: review\nSections: verdict\nA sentence that states a judgment may use a judgment word."


class Reviewed(FakeAgentRunner):
    """The analyst saves; each reviewer reports its rounds of findings in turn."""

    def __init__(self, **findings_by_reviewer) -> None:
        super().__init__(Say("saved"))
        self._findings = {name.replace("_", "-"): list(rounds) for name, rounds in findings_by_reviewer.items()}
        self.scope = None

    def run(self, task, on_event, cancelled):
        result = super().run(task, on_event, cancelled)
        if task.agent in REVIEWERS:
            rounds = self._findings.get(task.agent)
            self.scope.report_findings(run_id=task.run_id, step=task.step, findings=rounds.pop(0) if rounds else [])
        return result


class World:
    def __init__(self, inputs=SETTLED_PROJECTION, researched=True,
                 saved_at=lambda company: datetime.now(UTC)) -> None:
        self.noted: list[tuple[str, tuple[str, ...]]] = []
        self.plan = VerdictPlan(lambda company: researched, lambda company: inputs, saved_at,
                                lambda company, points: self.noted.append((company, points)))
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company(ALFA, "0000000002", ALFA, "1231"))
            store.mark_loaded(ALFA, datetime.now(UTC))

    def work(self, runner) -> dict:
        service = RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))
        run_id = service.start_run(kind="verdict", company="alfa", request={}, budget_usd=None)["id"]
        runner.scope = RunScope(self.runs, self.storage)
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(*DEFINITIONS), 1),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        steps = {step.key: step.status for step in self.runs.steps(run_id)}
        return {**service.run(run_id=run_id), "step_statuses": steps}


@pytest.mark.parametrize("changes, reason", [
    ({"state": "proposed", "settled_at": None},
     "ALFA's projection is not settled; settle it with the company's assistant first"),
    ({"state": "changed_since_settled"},
     "ALFA's projection was changed after it was settled on 2026-12-05; settle it again first"),
])
def test_an_unsettled_projection_is_refused_at_the_start(changes, reason):
    with pytest.raises(RunRefused) as refusal:
        World(inputs=replace(SETTLED_PROJECTION, **changes)).work(FakeAgentRunner())

    assert list(refusal.value.reasons) == [reason]


def test_every_reason_to_refuse_is_given_at_once():
    with pytest.raises(RunRefused) as refusal:
        World(inputs=None, researched=False).work(FakeAgentRunner())

    assert list(refusal.value.reasons) == [
        "ALFA is not researched; run research first", "ALFA has no projection; propose and settle one first"]


def test_the_reviewers_follow_the_analyst_under_the_review_keys():
    runner = Reviewed()

    run = World().work(runner)

    assert (run["status"], run["result"], run["budget_usd"]) == ("completed", "verdict saved", 5.0)
    assert list(run["step_statuses"]) == [
        "write.verdict", "review.verdict.0.prose-reviewer", "review.verdict.0.fact-checker", "confirm"]
    assert [(task.agent, task.input) for task in runner.tasks] == [
        ("verdict-analyst", WRITE), ("prose-reviewer", REVIEW), ("fact-checker", REVIEW)]


def test_a_fix_follows_findings_at_most_twice():
    runner = Reviewed(fact_checker=[["wrong figure"], ["still wrong"], ["still wrong"], ["never asked"]])

    run = World().work(runner)

    fixes = [task for task in runner.tasks if task.agent == "verdict-analyst"][1:]
    assert [task.input for task in fixes] == ["fact-checker: wrong figure", "fact-checker: still wrong"]
    assert [task.conversation for task in fixes] == ["conversation-1", "conversation-1"]
    assert [key for key in run["step_statuses"] if key.startswith("fix.")] == ["fix.verdict.1", "fix.verdict.2"]


def test_a_finding_left_is_reported_and_the_verdict_is_kept():
    runner = Reviewed(prose_reviewer=[["too long"]] * 2, fact_checker=[["wrong figure"]] * 3)
    world = World()

    run = world.work(runner)

    assert run["status"] == "completed"
    assert run["result"] == "verdict saved\nFindings left:\nfact-checker: wrong figure\nOpen prose points: 1."
    assert world.noted == [(ALFA, ("too long",))]
    assert [task.agent for task in runner.tasks if task.step.startswith("review.verdict.2.")] == ["fact-checker"]


def test_prose_points_alone_are_no_finding_left_on_a_verdict():
    world = World()

    run = world.work(Reviewed(prose_reviewer=[["too long"]] * 2))

    assert run["result"] == "verdict saved\nOpen prose points: 1."
    assert world.noted == [(ALFA, ("too long",))]


@pytest.mark.parametrize("saved_at", [None, datetime(2026, 12, 1, tzinfo=UTC)], ids=["none", "an earlier one"])
def test_a_run_that_saved_no_verdict_fails(saved_at):
    run = World(saved_at=lambda company: saved_at).work(Reviewed())

    assert (run["status"], run["error"]) == ("failed", "step confirm failed: the verdict was not saved")
