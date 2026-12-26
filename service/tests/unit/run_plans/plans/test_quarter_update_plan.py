from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import pytest

from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
)
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company, KpiDefinition, WrittenPeriod
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import QuarterUpdatePlan, QuarterWork
from solidus.run_plans.ports.facade import StepResult
from solidus.runs.ports.facade import AgentDefinition, AgentResult, RunRefused
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

AGENTS = tuple(AgentDefinition(name, "Works.", "You work.", (), "small", "low", False) for name in (
    "call-analyst", "call-trend-analyst", "fact-checker", "judgment-analyst", "kpi-reader", "prose-reviewer"))
REVIEWERS = ("prose-reviewer", "fact-checker")
QUARTER = WrittenPeriod("Q", 2026, 1)
STORES, MEMBERS = (KpiDefinition("ACME", name, name, "Counted at the quarter's end.", "count", "Q", "web")
                   for name in ("stores_opened", "members"))
CALL = "calls/FY2026Q1"
GUIDANCE = "statement:guidance_against_results"
INSIDERS = "statement:insider_transactions"
WITH_A_COMMA = "line:breakdown:regions/Asia Pacific, Latin America"
NOT_LISTS = "request.sections and request.judgments must be lists of text"


@dataclass(frozen=True)
class Offer:
    """What the plan reads of what the preview's rule answers."""

    offered: bool = True
    reason: str | None = None
    call_section: str | None = CALL
    call_trends: bool = True
    judgments: tuple[str, ...] = (GUIDANCE, INSIDERS)


NOTHING_NEW = Offer(False, "ACME's research already rests on FY2026Q1", None, False, ())


class World:
    """`done` holds what the service and the agents did, in order; `offer` shrinks as they save."""

    def __init__(self, offer: Offer | None = Offer(), after_refresh: Offer | None = None,
                 waiting: Sequence[KpiDefinition] = (), rule_reads: Sequence[str] = (),
                 refresh_error: str | None = None) -> None:
        self.offer, self.after_refresh, self.refresh_error = offer, after_refresh, refresh_error
        self.waiting = {definition.name: definition for definition in waiting}
        self.rule_reads = rule_reads
        self.done: list[str] = []
        self.withheld: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
        self.plan = QuarterUpdatePlan(QuarterWork(
            selectable=lambda company: self.offer,
            refresh=self._refresh,
            read_kpis_by_rule=self._read_by_rule,
            kpis_waiting=lambda company: [(each, QUARTER, None) for each in self.waiting.values()],
            withhold=self._withhold,
            panels=lambda company: ((3, "Revenue"),),
        ))
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
            store.mark_loaded("ACME", datetime.now(UTC))

    @property
    def service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))

    def work(self, runner: "Analysts", **request) -> dict:
        run_id = self.service.start_run(kind="quarter_update", company="ACME", request=request, budget_usd=None)["id"]
        return self._worked(run_id, runner)

    def carry_on(self, run_id: int, runner: "Analysts") -> dict:
        self.service.continue_run(run_id=run_id, budget_usd=None)
        return self._worked(run_id, runner)

    def _worked(self, run_id: int, runner: "Analysts") -> dict:
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(*AGENTS), 1),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        return {**self.service.run(run_id=run_id), "steps": self.runs.steps(run_id)}

    def _refresh(self, company: str) -> str:
        self.done.append("refresh")
        if self.refresh_error:
            raise RuntimeError(self.refresh_error)
        self.offer = self.after_refresh or self.offer
        return "collected through 2025-08-31"

    def _read_by_rule(self, company: str) -> str:
        self.done.append("rule")
        for name in self.rule_reads:
            del self.waiting[name]
        return "read by rule"

    def _withhold(self, company: str, keys: Sequence[str], findings: Sequence[str]) -> str:
        self.withheld.append((company, tuple(keys), tuple(findings)))
        return ", ".join(keys)


class Analysts(FakeAgentRunner):
    """Every agent does its part, so what it saved is no longer offered; the fact checker always reports the findings
    given for its subject."""

    def __init__(self, world: World, findings: dict[str, list[str]] | None = None, fails_at: str | None = None,
                 leaves: Sequence[str] = ()) -> None:
        super().__init__(run_scope=RunScope(world.runs, world.storage))
        self.world, self.findings, self.fails_at, self.leaves = world, findings or {}, fails_at, leaves

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.tasks.append(task)
        self.world.done.append(task.step)
        if task.step == self.fails_at:
            return AgentResult("", "failed", "broke", (), 0.0, None)
        if task.agent in REVIEWERS:
            subject = task.step.removeprefix("review.").rsplit(".", 2)[0]
            found = self.findings.get(subject, []) if task.agent == "fact-checker" else []
            self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=found)
        self._save(task)
        return AgentResult("Done.", "completed", None, (), 0.0, None)

    def _save(self, task) -> None:
        offer = self.world.offer
        if task.agent == "kpi-reader":
            self.world.waiting.clear()
        if task.step.startswith("write.calls."):
            self.world.offer = replace(offer, call_section=None)
        if task.step == "write.call_trends":
            self.world.offer = replace(offer, call_trends=False)
        if task.agent == "judgment-analyst":
            target = task.input.splitlines()[2].removeprefix("Target: ")
            if target not in self.leaves:
                self.world.offer = replace(
                    offer, judgments=tuple(each for each in offer.judgments if each != target))

    @property
    def steps(self) -> list[str]:
        return [task.step for task in self.tasks]


def keys(world: World, done: dict[str, StepResult], **request) -> list[str]:
    return [step.key for step in world.plan.steps({"company": "ACME", **request}, done)]


def refreshed(*selected: str) -> dict[str, StepResult]:
    return {"refresh": StepResult("\n".join(["collected through 2025-08-31", *selected]), (), None)}


def test_nothing_starts_before_the_refresh_is_done():
    world = World(waiting=(STORES,))

    assert keys(world, {}) == ["refresh"]
    run = world.work(Analysts(world))
    assert world.done[0] == "refresh"
    assert (run["status"], run["budget_usd"]) == ("completed", 5)


def test_a_failed_refresh_fails_the_run_before_any_agent():
    world = World(waiting=(STORES,), refresh_error="the refresh of ACME failed: no answer")
    runner = Analysts(world)

    run = world.work(runner)

    assert (run["status"], run["error"]) == (
        "failed", "step refresh failed: the refresh of ACME failed: no answer")
    assert (world.done, runner.steps) == (["refresh"], [])


def test_the_reader_runs_only_for_kpis_the_rule_left():
    world = World(waiting=(STORES, MEMBERS), rule_reads=("stores_opened",))
    runner = Analysts(world)

    world.work(runner, sections=[], judgments=[])

    assert world.done == ["refresh", "rule", "kpi_reader"]
    assert "name: members" in runner.tasks[0].input and "stores_opened" not in runner.tasks[0].input


def test_no_reader_when_the_rule_read_every_kpi():
    world = World(waiting=(STORES,), rule_reads=("stores_opened",))

    world.work(Analysts(world), sections=[], judgments=[])

    assert world.done == ["refresh", "rule"]


def test_no_reader_when_kpis_is_false():
    world = World(waiting=(STORES,))

    run = world.work(Analysts(world), sections=[], judgments=[], kpis=False)

    assert world.done == ["refresh", "rule"]
    assert "still missing: stores_opened for FY2026 Q1" in run["result"]


def test_a_refused_start_lists_every_reason():
    world = World()

    with pytest.raises(RunRefused) as refused:
        world.work(Analysts(world), sections=["business", "call_trends"], judgments=["panel:7"], kpis="no")

    assert list(refused.value.reasons) == [
        "request.kpis must be true or false",
        "request.sections names business; this update can write calls/FY2026Q1, call_trends",
        "call_trends needs calls/FY2026Q1, which is not written; select it too",
        f"request.judgments names panel:7; this update can renew {GUIDANCE}, {INSIDERS}"]


def test_an_update_that_is_not_offered_is_refused_with_its_reason():
    plan = World(NOTHING_NEW).plan

    assert plan.refusals("ACME", {}) == [NOTHING_NEW.reason]
    assert plan.refusals("ACME", {"sections": "business", "judgments": ["panel:7"]}) == [
        NOT_LISTS, NOTHING_NEW.reason]


@pytest.mark.parametrize("request_body", [
    {"sections": "call_trends"}, {"judgments": {INSIDERS: 1}}, {"sections": [3]}, {"sections": 0, "judgments": 0}])
def test_a_selection_that_is_no_list_of_text_is_refused_once(request_body):
    assert World().plan.refusals("ACME", request_body) == [NOT_LISTS]


def test_a_company_that_is_not_loaded_adds_no_reason_of_its_own():
    plan = World(offer=None).plan

    assert plan.refusals("NONE", {"sections": ["business"]}) == []
    assert plan.refusals("NONE", {"kpis": 1}) == ["request.kpis must be true or false"]


def test_a_refusal_says_when_nothing_of_a_kind_can_be_chosen():
    plan = World(Offer(call_section=None, call_trends=False, judgments=(INSIDERS,))).plan

    assert plan.refusals("ACME", {"sections": ["call_trends"]}) == [
        "request.sections names call_trends; this update can write no section"]


def test_call_trends_alone_is_accepted_once_the_call_is_written():
    assert World(Offer(call_section=None)).plan.refusals("ACME", {"sections": ["call_trends"]}) == []


@pytest.mark.parametrize("request_body", [{}, {"sections": None, "judgments": None, "kpis": None}])
def test_an_empty_request_takes_the_previews_selection(request_body):
    world = World()

    run = world.work(Analysts(world), **request_body)

    assert run["steps"][0].text.split("\n") == [
        "collected through 2025-08-31", f"section {CALL}", "section call_trends",
        f"judgment {GUIDANCE}", f"judgment {INSIDERS}"]


def test_a_field_left_out_takes_what_the_refresh_brought_and_a_given_one_is_kept():
    world = World(Offer(call_section=None, judgments=(INSIDERS,)), after_refresh=Offer(judgments=(GUIDANCE,)))

    run = world.work(Analysts(world), judgments=[INSIDERS, INSIDERS])

    assert run["steps"][0].text.split("\n")[1:] == [
        f"section {CALL}", "section call_trends", f"judgment {INSIDERS}"]
