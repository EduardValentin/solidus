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
from solidus.research_items.usecases.facade import SECTIONS, STANDARD_JUDGMENTS
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import CloseGapsPlan, ResearchPlan, ResearchWork
from solidus.run_plans.ports.facade import StepResult
from solidus.runs.ports.facade import AgentDefinition, AgentResult, RunRefused
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

AGENTS = tuple(AgentDefinition(name, "Works.", "You work.", (), "small", "low", False) for name in (
    "business-analyst", "call-analyst", "call-trend-analyst", "competitor-analyst", "data-collector",
    "coherence-reviewer", "fact-checker", "judgment-analyst", "management-analyst", "prose-reviewer"))
REVIEWERS = ("prose-reviewer", "fact-checker")
NO_GAPS = {"line_items": [], "breakdowns": []}
EIGHT_QUARTERS = ("FY2026Q2", "FY2026Q1", "FY2025Q4", "FY2025Q3", "FY2025Q2", "FY2025Q1", "FY2024Q4", "FY2024Q3")
CLEAN = StepResult("", (), None)
READY = {"peers.link": CLEAN, "peers.load": CLEAN, "summary": CLEAN}
JUDGED_AT_ONCE = [f"judge.statement.{entry.key}" for entry in STANDARD_JUDGMENTS
                  if entry.key != "guidance_against_results"]
GUIDANCE = "judge.statement.guidance_against_results"
A_LIST = "request.peers must be a list of tickers; leave it out to use the linked peers or to have them picked"


class World:
    """`done` holds what the service and the agents did, in order."""

    def __init__(self, linked: Sequence[str] = (), gaps: Sequence[str] = (),
                 quarters: Sequence[str] = ("FY2026Q1",), panels: Sequence[tuple[int, str]] = (),
                 load_error: str | None = None, stuck: Sequence[str] = ()) -> None:
        self.linked, self.gaps, self.load_error = list(linked), list(gaps), load_error
        self.stuck = stuck
        self.unsaved: set[str] = set()
        self.done: list[str] = []
        self.closed: list[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = []
        self.withheld: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
        work = ResearchWork(self._link, self._load, lambda company: tuple(self.linked), lambda company: quarters,
                            lambda company: panels, self._withhold, self._close, self._states)
        self.plan = ResearchPlan(work, CloseGapsPlan(self._gaps_of, lambda company: tuple(self.linked),
                                                   lambda ticker: "complete_with_gaps"))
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

    def _states(self, company: str) -> dict[str, str]:
        calls = [f"calls/{quarter}" for quarter in EIGHT_QUARTERS]
        return {key: "has_findings" if key in self.stuck else "passed"
                for key in [*calls, *(entry.key for entry in SECTIONS)] if key not in self.unsaved}

    def _withhold(self, company: str, keys: Sequence[str], findings: Sequence[str]) -> str:
        self.withheld.append((company, tuple(keys), tuple(findings)))
        return ", ".join(key for key in keys if any(f": {key}: " in finding for finding in findings))


    def _close(self, company: str, keys: Sequence[str], findings: Sequence[str], points: Sequence[str],
               broken: Sequence[str] = ()) -> str:
        self.closed.append((company, tuple(keys), tuple(findings), tuple(points)))
        return ", ".join(key for key in keys if key in self.stuck)


class Researchers(FakeAgentRunner):
    """Every agent does its part; each reviewer always reports the findings given for its subject."""

    def __init__(self, world: World, picks: Sequence[str] = (), findings: dict[str, list[str]] | None = None,
                 fails_at: str | None = None, points: dict[str, list[str]] | None = None) -> None:
        super().__init__(run_scope=RunScope(world.runs, world.storage))
        self.world, self.picks, self.findings, self.fails_at = world, picks, findings or {}, fails_at
        self.points = points or {}

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.tasks.append(task)
        self.world.done.append(task.step)
        if task.step == "peers.pick":
            picked = self.picks[:1] if self.fails_at == task.step else self.picks
            self.world.linked += [peer for peer in picked if peer not in self.world.linked]
        if task.step == self.fails_at:
            return AgentResult("", "failed", "broke", (), 0.0, None)
        if task.agent == "coherence-reviewer":
            self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=[])
        if task.agent in REVIEWERS:
            subject = task.step.removeprefix("review.").rsplit(".", 2)[0]
            found = (self.findings if task.agent == "fact-checker" else self.points).get(subject, [])
            self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=found)
        if task.agent == "data-collector":
            self.world.gaps.remove(task.step.removeprefix("collect."))
        return AgentResult("Done.", "completed", None, (), 0.0, None)

    @property
    def steps(self) -> list[str]:
        return [task.step for task in self.tasks]


def passed(*subjects: str) -> dict[str, StepResult]:
    return {key: CLEAN for subject in subjects for key in (
        f"write.{subject}", *(f"review.{subject}.0.{reviewer}" for reviewer in REVIEWERS))}


def reported(subject: str, finding: str) -> dict[str, StepResult]:
    done = {f"write.{subject}": CLEAN, f"fix.{subject}.1": CLEAN, f"fix.{subject}.2": CLEAN}
    for number in range(3):
        done[f"review.{subject}.{number}.prose-reviewer"] = CLEAN
        done[f"review.{subject}.{number}.fact-checker"] = StepResult("", (finding,), None)
    return done


def ended(subject: str) -> dict[str, StepResult]:
    """The steps that end a reported review, with nothing left withheld."""
    return {f"withhold.{subject}": StepResult("kept", (), None), f"cut.{subject}": CLEAN,
            f"check.{subject}.0": CLEAN, f"settle.{subject}": CLEAN}


def keys(world: World, done: dict[str, StepResult]) -> list[str]:
    return [step.key for step in world.plan.steps({"company": "ACME"}, done)]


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
    assert keys[:7] == ["peers.link", "peers.load", "recheck.ACME", "collect.ACME",
                        "recheck.LULU", "collect.LULU", "summary"]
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


def test_each_of_the_latest_eight_quarters_gets_a_call_subject():
    world = World(linked=("LULU",), quarters=EIGHT_QUARTERS, panels=((3, "Revenue"), (7, "Debt")))
    runner = Researchers(world)

    world.work(runner)

    written = [task for task in runner.tasks if task.step.startswith("write.calls.")]
    assert [(task.step, task.agent) for task in written] == [
        (f"write.calls.{quarter}", "call-analyst") for quarter in EIGHT_QUARTERS]
    assert written[0].input == (
        "Company: ACME\nTask: write\nSections: calls/FY2026Q2\nPanels: 3 Revenue; 7 Debt")


def test_call_trends_waits_for_every_call_subject():
    world = World(quarters=EIGHT_QUARTERS[:2])
    first = READY | passed("calls.FY2026Q2")
    left_with_findings = first | reported("calls.FY2026Q1", "calls/FY2026Q1: 1: source: wrong")

    assert "write.call_trends" not in keys(world, first)
    assert "write.call_trends" not in keys(world, left_with_findings)
    assert "write.call_trends" not in keys(world, left_with_findings | {"withhold.calls.FY2026Q1": CLEAN})
    assert "write.call_trends" in keys(world, left_with_findings | ended("calls.FY2026Q1"))
    assert "write.call_trends" in keys(world, first | passed("calls.FY2026Q1"))


def test_a_company_with_no_reported_quarter_still_gets_its_trends():
    assert "write.call_trends" in keys(World(quarters=()), READY)


def test_management_and_the_guidance_judgment_wait_for_call_trends():
    world = World()
    called = READY | passed("calls.FY2026Q1")

    assert {"write.management", GUIDANCE}.isdisjoint(keys(world, called | {"write.call_trends": CLEAN}))
    assert {"write.management", GUIDANCE} <= set(keys(world, called | passed("call_trends")))


def test_ready_steps_come_in_the_fixed_order():
    world = World(quarters=EIGHT_QUARTERS[:2])
    finding = "competitors: 1: source: wrong"

    assert keys(world, READY) == [
        "write.calls.FY2026Q2", "write.calls.FY2026Q1", "write.business", "write.competitors", *JUDGED_AT_ONCE]
    assert keys(world, READY | passed("calls.FY2026Q2", "calls.FY2026Q1") | reported("competitors", finding)) == [
        "withhold.competitors", "write.call_trends", "write.business", *JUDGED_AT_ONCE]
    assert keys(world, READY | passed("calls.FY2026Q2", "calls.FY2026Q1", "call_trends")) == [
        "write.management", "write.business", "write.competitors", *JUDGED_AT_ONCE, GUIDANCE]


def test_a_run_writes_every_section_and_every_standard_judgment_of_the_catalogue():
    world = World(linked=("LULU",))
    runner = Researchers(world)

    run = world.work(runner)

    written = [key for task in runner.tasks if task.step.startswith("write.")
               for key in task.input.splitlines()[2].removeprefix("Sections: ").split(", ")]
    targets = [task.input for task in runner.tasks if task.agent == "judgment-analyst"]
    assert sorted(written) == sorted(
        ["calls/FY2026Q1", *(entry.key for entry in SECTIONS if entry.key != "verdict")])
    assert sorted(targets) == sorted(
        f"Company: ACME\nTask: judge\nTarget: statement:{entry.key}" for entry in STANDARD_JUDGMENTS)
    assert run["result"] == ("Peers: LULU.\n11 of 11 sections passed their reviews.\n"
                             "No section was withheld.\n9 judgments were asked for.")


FINDING = "capital_allocation: 2: source: the filing says otherwise"


def test_a_finding_left_after_two_fixes_is_cut_and_the_result_names_it():
    world = World(linked=("LULU",))
    runner = Researchers(world, findings={"management": [FINDING]})

    run = world.work(runner)

    assert [step for step in runner.steps if step.startswith(("fix.", "cut."))] == [
        "fix.management.1", "fix.management.2", "cut.management"]
    assert "check.management.0" in runner.steps
    assert "review.management.2.prose-reviewer" not in runner.steps
    assert world.withheld == [
        ("ACME", ("management", "capital_allocation"), (f"fact-checker: {FINDING}",))]
    assert run["status"] == "completed"
    assert run["result"] == ("Peers: LULU.\n11 of 11 sections passed their reviews.\n"
                             f"Cut, or given a source, for these findings:\n{FINDING}\n"
                             "No section was withheld.\n9 judgments were asked for.")


def test_a_section_the_cut_did_not_bring_through_stays_withheld():
    world = World(linked=("LULU",), stuck=("capital_allocation",))
    runner = Researchers(world, findings={"management": [FINDING]})

    run = world.work(runner)

    assert run["result"] == ("Peers: LULU.\n10 of 11 sections passed their reviews.\n"
                             "Withheld with findings: capital_allocation.\n9 judgments were asked for.")


def test_prose_points_left_withhold_nothing_and_are_counted():
    world = World(linked=("LULU",))
    point = "competitors: 3: clarity: explain the term"
    runner = Researchers(world, points={"competitors": [point, point.replace("3", "4")]})

    run = world.work(runner)

    assert world.withheld == []
    assert not [step for step in runner.steps if step.startswith("cut.")]
    assert world.closed == [("ACME", ("competitors",), (), (point, point.replace("3", "4")))]
    assert run["result"] == ("Peers: LULU.\n11 of 11 sections passed their reviews.\n"
                             "Open prose points: 2.\nNo section was withheld.\n9 judgments were asked for.")


@pytest.mark.parametrize("stored, lines", [
    (("business",), "Shown as passed, but not through every review: explain_simply, competitive_position, "
                    "customers, strategy, risks.\nWithheld with findings: business."),
    ((), "Shown as passed, but not through every review: explain_simply, competitive_position, business, "
         "customers, strategy, risks.\nNo section was withheld."),
])
def test_the_result_of_a_run_stopped_during_a_cut_says_what_is_stored(stored, lines):
    world = World(linked=("LULU",), stuck=stored)
    done = READY | reported("business", "business: 1: source: wrong") | {
        "withhold.business": StepResult("business", (), None)}
    passed_count = 0

    assert world.plan.result({"company": "ACME"}, done) == (
        f"Peers: LULU.\n{passed_count} of 11 sections passed their reviews.\n{lines}\n"
        "0 judgments were asked for.")


def test_a_section_that_was_never_saved_does_not_count_as_passed():
    world = World(linked=("LULU",))
    world.unsaved.add("competitors")
    done = READY | reported("competitors", "competitors: 0: missing: it is not saved") | {
        "withhold.competitors": CLEAN, "close.competitors": CLEAN}

    assert world.plan.result({"company": "ACME"}, done) == (
        "Peers: LULU.\n0 of 11 sections passed their reviews.\n"
        "No section was withheld.\n0 judgments were asked for.")


@pytest.mark.parametrize("fails_at", [
    "collect.ACME", "write.business", "review.competitors.0.fact-checker", "fix.management.1", GUIDANCE])
def test_continuing_repeats_no_done_step(fails_at):
    world = World(linked=("LULU",), gaps=("ACME",))
    findings = {"management": ["management: 1: source: wrong"]}
    first = Researchers(world, findings=findings, fails_at=fails_at)
    failed = world.work(first)

    second = Researchers(world, findings=findings)
    continued = world.carry_on(failed["id"], second)

    assert (failed["status"], first.steps[-1]) == ("failed", fails_at)
    assert (continued["status"], second.steps.count(fails_at)) == ("completed", 1)
    assert set(first.steps[:-1]).isdisjoint(second.steps)
    assert world.done.count("load") == 1
    assert {step.status for step in continued["steps"]} == {"done"}
