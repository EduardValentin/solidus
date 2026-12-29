from contextlib import closing
from datetime import UTC, datetime

import pytest

from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
)
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import CloseGapsPlan
from solidus.runs.ports.facade import AgentDefinition, AgentResult
from solidus.runs.usecases.facade import RunPorts, RunService

COLLECTOR = AgentDefinition("data-collector", "Collects.", "You collect.", ("read_data",), "small", "low", False)
NO_GAPS = {"line_items": [], "breakdowns": []}


def line_item(name: str, *years: int) -> dict:
    return {"line_item": name, "problem": "no source found", "fiscal_years": list(years)}


class World:
    def __init__(self, gaps: dict[str, dict], peers: tuple[str, ...] = ()) -> None:
        self.gaps = gaps
        self.plan = CloseGapsPlan(lambda ticker: self.gaps.get(ticker, NO_GAPS), lambda company: list(peers),
                                  lambda ticker: "complete_with_gaps")
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
            store.mark_loaded("ACME", datetime.now(UTC))

    def work(self, runner) -> dict:
        run_id = self._service().start_run(kind="close_gaps", company="ACME", request={}, budget_usd=None)["id"]
        return self._worked(run_id, runner)

    def carry_on(self, run_id: int, runner) -> dict:
        self._service().continue_run(run_id=run_id, budget_usd=None)
        return self._worked(run_id, runner)

    def _service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))

    def _worked(self, run_id: int, runner) -> dict:
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(COLLECTOR), 1),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        return {**self._service().run(run_id=run_id), "steps": self.runs.steps(run_id)}


class Collector(FakeAgentRunner):
    """Closes the named gaps of its company, and ends with the text given for it."""

    def __init__(self, world: World, closes: dict[str, set[str]], says: dict[str, str]) -> None:
        super().__init__()
        self.world, self.closes, self.says = world, closes, says

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.tasks.append(task)
        ticker = task.step.removeprefix("collect.")
        gaps = self.world.gaps[ticker]
        closed = self.closes.get(ticker, set())
        self.world.gaps[ticker] = {
            "line_items": [gap for gap in gaps["line_items"] if gap["line_item"] not in closed],
            "breakdowns": [name for name in gaps["breakdowns"] if name not in closed],
        }
        return AgentResult(self.says.get(ticker, ""), "completed", None, (), 0.0, None)


def two_companies() -> World:
    return World({"ACME": {"line_items": [line_item("cost_of_revenue", 2019, 2020)], "breakdowns": ["segments"]},
                  "BETA": {"line_items": [], "breakdowns": ["regions"]}}, peers=("BETA",))


def test_the_collector_runs_for_each_company_that_has_a_gap():
    world = two_companies()
    runner = FakeAgentRunner(Say("Read."))

    run = world.work(runner)

    assert [(task.step, task.agent, task.input) for task in runner.tasks] == [
        ("collect.ACME", "data-collector",
         "ACME\nincome: cost_of_revenue (no source found) 2020,2019\nbreakdowns: segments"),
        ("collect.BETA", "data-collector", "BETA\nbreakdowns: regions"),
    ]
    assert [step.key for step in run["steps"]] == [
        "recheck.ACME", "collect.ACME", "recheck.BETA", "collect.BETA", "summary"]
    assert (run["status"], run["budget_usd"]) == ("completed", 3)


def test_a_peer_without_gaps_gets_no_collector():
    world = World({"ACME": {"line_items": [], "breakdowns": ["segments"]}}, peers=("BETA",))
    runner = FakeAgentRunner(Say("Read."))

    run = world.work(runner)

    assert [task.step for task in runner.tasks] == ["collect.ACME"]
    assert run["result"] == "ACME: closed none; left segments"


@pytest.mark.parametrize("claim", ["cost_of_revenue: closed", "- **cost_of_revenue**: closed",
                                   "`cost_of_revenue: closed`",
                                   "1. cost_of_revenue: closed"])
def test_the_summary_names_what_was_closed_and_what_is_left(claim):
    world = two_companies()
    runner = Collector(world, closes={"ACME": {"cost_of_revenue"}, "BETA": {"regions"}},
                       says={"ACME": f"{claim}\nsegments: closed\nrevenue_total: closed",
                             "BETA": "regions: left, no rows add up"})

    run = world.work(runner)

    assert run["result"] == "ACME: closed cost_of_revenue; left segments\nBETA: closed regions; left none"


def test_no_gap_anywhere_starts_no_agent():
    world = World({}, peers=("BETA",))
    runner = FakeAgentRunner()

    run = world.work(runner)

    assert runner.tasks == []
    assert (run["status"], run["estimated_usd"], run["result"]) == ("completed", 0, "No gap is left.")
    assert [(step.key, step.agent) for step in run["steps"]] == [("summary", None)]


def test_a_continued_run_whose_failed_collector_left_no_gap_says_none_is_left():
    world = World({"ACME": {"line_items": [], "breakdowns": ["segments"]}})

    class ClosesThenFails(FakeAgentRunner):
        def run(self, task, on_event, cancelled) -> AgentResult:
            world.gaps.clear()
            return AgentResult("", "failed", "broke", (), 0.0, None)

    failed = world.work(ClosesThenFails())
    continued = world.carry_on(failed["id"], FakeAgentRunner())

    assert (failed["status"], continued["status"], continued["result"]) == (
        "failed", "completed", "ACME: closed segments; left none")


def test_shared_rules_are_reapplied_after_each_collector_before_spending_on_the_next_peer():
    world = two_companies()
    checked = []

    def recheck(ticker):
        checked.append(ticker)
        if ticker == "BETA" and not world.gaps["ACME"]["breakdowns"]:
            world.gaps[ticker] = NO_GAPS
        return "complete"

    world.plan = CloseGapsPlan(world.gaps.get, lambda company: ["BETA"], recheck)
    runner = Collector(world, {"ACME": {"segments", "cost_of_revenue"}}, {"ACME": "segments: closed"})

    run = world.work(runner)

    assert run["status"] == "completed"
    assert checked == ["ACME", "BETA"]
    assert "BETA: closed regions; left none" in run["result"]
    assert [task.step for task in runner.tasks] == ["collect.ACME"]


def test_only_open_years_reach_the_agent_and_the_service_verifies_closure_without_an_agent_recount():
    world = two_companies()

    def recheck(ticker):
        world.gaps[ticker] = {"line_items": [line_item("cost_of_revenue", 2019)], "breakdowns": []}

    world.plan = CloseGapsPlan(world.gaps.get, lambda company: [], recheck)
    runner = Collector(world, {"ACME": {"cost_of_revenue"}}, {"ACME": "Done"})

    run = world.work(runner)

    assert [task.input for task in runner.tasks] == ["ACME\nincome: cost_of_revenue (no source found) 2019"]
    assert run["result"] == "ACME: closed cost_of_revenue, segments; left none"


def test_a_gap_without_a_collector_tool_stays_visible_without_spending_an_agent_call():
    world = World({"ACME": {"line_items": [line_item("shares_outstanding", 2025)], "breakdowns": []}})
    world.plan = CloseGapsPlan(world.gaps.get, lambda company: [], lambda ticker: "complete_with_gaps")
    runner = FakeAgentRunner()

    run = world.work(runner)

    assert runner.tasks == []
    assert run["result"] == "ACME: closed none; left shares_outstanding"
