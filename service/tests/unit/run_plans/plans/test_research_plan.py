from collections.abc import Sequence
from contextlib import closing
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
from solidus.kernel.facade import Company
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import CloseGapsPlan, ResearchPlan, ResearchWork
from solidus.runs.ports.facade import AgentDefinition, AgentResult, RunRefused
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

AGENTS = tuple(AgentDefinition(name, "Works.", "You work.", (), "small", "low", False) for name in (
    "business-analyst", "call-analyst", "call-trend-analyst", "competitor-analyst", "data-collector",
    "fact-checker", "judgment-analyst", "management-analyst", "prose-reviewer"))
REVIEWERS = ("prose-reviewer", "fact-checker")
NO_GAPS = {"line_items": [], "breakdowns": []}
A_LIST = "request.peers must be a list of tickers; leave it out to use the linked peers or to have them picked"


class World:
    """`done` holds what the service and the agents did, in order."""

    def __init__(self, linked: Sequence[str] = (), gaps: Sequence[str] = (),
                 quarters: Sequence[str] = ("FY2026Q1",), panels: Sequence[tuple[int, str]] = (),
                 load_error: str | None = None) -> None:
        self.linked, self.gaps, self.load_error = list(linked), list(gaps), load_error
        self.done: list[str] = []
        self.withheld: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
        work = ResearchWork(self._link, self._load, lambda company: tuple(self.linked), lambda company: quarters,
                            lambda company: panels, self._withhold)
        self.plan = ResearchPlan(work, CloseGapsPlan(self._gaps_of, lambda company: tuple(self.linked)))
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
            store.mark_loaded("ACME", datetime.now(UTC))

    @property
    def service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))

    def work(self, runner: "Researchers", **request) -> dict:
        run_id = self.service.start_run(kind="research", company="ACME", request=request, budget_usd=None)["id"]
        return self._worked(run_id, runner)

    def carry_on(self, run_id: int, runner: "Researchers") -> dict:
        self.service.continue_run(run_id=run_id, budget_usd=None)
        return self._worked(run_id, runner)

    def _worked(self, run_id: int, runner: "Researchers") -> dict:
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(*AGENTS), 1),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        return {**self.service.run(run_id=run_id), "steps": self.runs.steps(run_id)}

    def _link(self, company: str, peers: Sequence[str]) -> str:
        self.done.append(f"link {','.join(peers)}")
        self.linked += [peer for peer in peers if peer not in self.linked]
        return f"peers linked: {', '.join(peers)}"

    def _load(self, company: str) -> str:
        self.done.append("load")
        if self.load_error:
            raise RuntimeError(self.load_error)
        return "peers loaded"

    def _gaps_of(self, ticker: str) -> dict:
        return {"line_items": [], "breakdowns": ["segments"]} if ticker in self.gaps else NO_GAPS

    def _withhold(self, company: str, keys: Sequence[str], findings: Sequence[str]) -> str:
        self.withheld.append((company, tuple(keys), tuple(findings)))
        return ", ".join(key for key in keys if any(f": {key}: " in finding for finding in findings))


class Researchers(FakeAgentRunner):
    """Every agent does its part; the fact checker always reports the findings given for its subject."""

    def __init__(self, world: World, picks: Sequence[str] = (), findings: dict[str, list[str]] | None = None,
                 fails_at: str | None = None) -> None:
        super().__init__(run_scope=RunScope(world.runs, world.storage))
        self.world, self.picks, self.findings, self.fails_at = world, picks, findings or {}, fails_at

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.tasks.append(task)
        self.world.done.append(task.step)
        if task.step == "peers.pick":
            picked = self.picks[:1] if self.fails_at == task.step else self.picks
            self.world.linked += [peer for peer in picked if peer not in self.world.linked]
        if task.step == self.fails_at:
            return AgentResult("", "failed", "broke", (), 0.0, None)
        if task.agent in REVIEWERS:
            subject = task.step.removeprefix("review.").rsplit(".", 2)[0]
            found = self.findings.get(subject, []) if task.agent == "fact-checker" else []
            self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=found)
        if task.agent == "data-collector":
            self.world.gaps.remove(task.step.removeprefix("collect."))
        return AgentResult("Done.", "completed", None, (), 0.0, None)

    @property
    def steps(self) -> list[str]:
        return [task.step for task in self.tasks]


def test_named_peers_are_linked_and_nobody_picks():
    world = World()
    runner = Researchers(world)

    run = world.work(runner, peers=["lulu", "DECK", "LULU"])

    assert world.done[:2] == ["link LULU,DECK", "load"]
    assert "peers.pick" not in runner.steps
    assert (run["status"], run["budget_usd"]) == ("completed", 25)


@pytest.mark.parametrize("request_body", [{}, {"peers": []}, {"peers": None}])
def test_linked_peers_are_kept_and_nobody_picks(request_body):
    world = World(linked=("LULU",))
    runner = Researchers(world)

    world.work(runner, **request_body)

    assert world.done[0] == "load"
    assert "peers.pick" not in runner.steps
    assert world.linked == ["LULU"]


def test_peers_are_picked_when_none_is_named_or_linked():
    world = World()
    runner = Researchers(world, picks=("LULU", "DECK", "SKX"))

    world.work(runner)

    assert world.done[:2] == ["peers.pick", "load"]
    assert (runner.tasks[0].agent, runner.tasks[0].input) == (
        "competitor-analyst", "Company: ACME\nTask: pick_peers")


def test_a_pick_that_failed_part_way_is_finished_by_the_continued_run():
    world = World()
    failed = world.work(Researchers(world, picks=("LULU", "DECK", "SKX"), fails_at="peers.pick"))
    left_linked = list(world.linked)

    runner = Researchers(world, picks=("LULU", "DECK", "SKX"))
    continued = world.carry_on(failed["id"], runner)

    assert (failed["status"], left_linked) == ("failed", ["LULU"])
    assert (continued["status"], runner.steps[0]) == ("completed", "peers.pick")
    assert world.linked == ["LULU", "DECK", "SKX"]


def test_a_company_with_no_peer_to_pick_is_researched_all_the_same():
    world = World()
    runner = Researchers(world)

    run = world.work(runner)

    assert runner.steps.count("peers.pick") == 1
    assert run["status"] == "completed"
    assert run["result"].startswith("No peer is linked.")


def test_peers_are_loaded_and_gaps_closed_before_the_competitor_analyst():
    world = World(linked=("LULU",), gaps=("ACME", "LULU"))

    run = world.work(Researchers(world))

    keys = [step.key for step in run["steps"]]
    assert world.done[:3] == ["load", "collect.ACME", "collect.LULU"]
    assert keys[:5] == ["peers.link", "peers.load", "collect.ACME", "collect.LULU", "summary"]
    assert keys.index("write.competitors") > keys.index("summary")


def test_a_peer_that_could_not_be_loaded_fails_the_run_before_any_agent():
    world = World(linked=("LULU",), load_error="LULU could not be loaded")
    runner = Researchers(world)

    run = world.work(runner)

    assert (run["status"], run["error"]) == ("failed", "step peers.load failed: LULU could not be loaded")
    assert runner.steps == []
    assert run["result"].startswith("Peers: LULU.\n0 of ")


def test_a_refused_start_lists_every_reason():
    world = World()

    with pytest.raises(RunRefused) as refused:
        world.work(Researchers(world), peers=["acme", "B", "C", "D", "E", "not a ticker"])

    assert list(refused.value.reasons) == [
        A_LIST,
        "request.peers names 5 companies; a research run takes at most 4",
        "request.peers names ACME itself; name other companies"]


@pytest.mark.parametrize("peers", ["LULU", {"LULU": 1}, [3], ["not a ticker"], 0, False])
def test_peers_that_are_no_list_of_tickers_are_refused_with_one_sentence(peers):
    assert World().plan.refusals("ACME", {"peers": peers}) == [A_LIST]


def test_a_company_named_twice_counts_once():
    assert World().plan.refusals("ACME", {"peers": ["B", "b", "C", "D", "E"]}) == []
