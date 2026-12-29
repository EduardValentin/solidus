"""A research run stopped while every finding withheld a section, continued under the rule that prose points do not."""
import re
from collections.abc import Sequence
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import partial

import pytest
from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryResearchStore,
    InMemoryRunStore,
    InMemoryStorage,
)
from fakes.verdict_inputs import FakeVerdictInputs
from solidus.app.runtime import close_named, section_states, withhold_named
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import calling_run, Company, LineItemValue, RunCaller
from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.facade import ResearchPorts, ResearchService
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import CloseGapsPlan, ResearchPlan, ResearchWork
from solidus.runs.ports.facade import AgentDefinition, AgentResult, RunStep
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

AGENTS = tuple(AgentDefinition(name, "Works.", "You work.", (), "small", "low", False) for name in (
    "business-analyst", "call-analyst", "call-trend-analyst", "competitor-analyst", "data-collector",
    "coherence-reviewer", "fact-checker", "judgment-analyst", "management-analyst", "prose-reviewer"))
REVIEWED = ("FY2026Q3", "FY2026Q2", "FY2026Q1", "FY2025Q4")
QUARTERS = (*REVIEWED, "FY2025Q3")
FACT_OPEN = {"FY2026Q3": "9: source: the call limits the point to the year's end",
             "FY2026Q1": "3: source: 'no reason is stated' is wrong"}
BODY = "It sells drinks.\n\nThe point holds all year."
CUT_BODY = "It sells drinks."


class Writers(FakeAgentRunner):
    """A cut saves its section without the finding's sentence; every other agent only does its step."""

    def __init__(self, runs, storage, research: ResearchPorts, broken: dict[str, str] | None = None) -> None:
        super().__init__(run_scope=RunScope(runs, storage))
        self.research = research
        self.broken = broken or {}

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.tasks.append(task)
        if task.agent in ("prose-reviewer", "fact-checker", "coherence-reviewer"):
            found = [self.broken[task.step]] if task.step in self.broken else []
            self.run_scope.report_findings(run_id=task.run_id, step=task.step, findings=found)
        if task.step.startswith(("cut.", "repair.")):
            [keys] = re.findall(r"^Sections: (.+)$", task.input, re.M)
            for key in keys.split(", "):
                saved_by_run(self.research, task.run_id, task.step, key, CUT_BODY)
        return AgentResult("Done.", "completed", None, (), 0.0, None)


def saved_by_run(research: ResearchPorts, run_id: int, step: str, key: str, body: str) -> None:
    token = calling_run.set(RunCaller(run_id, step))
    try:
        ResearchService(research).save_section(company="ACME", key=key, body=body)
    finally:
        calling_run.reset(token)


def stored_company() -> InMemoryStorage:
    storage = InMemoryStorage()
    with closing(storage.open()) as store, store.transaction():
        store.upsert_company(Company("ACME", "0000000002", "ACME", "1231"), datetime.now(UTC))
        store.mark_loaded("ACME", datetime.now(UTC))
        quarters = [(int(quarter[2:6]), int(quarter[-1])) for quarter in QUARTERS]
        store.replace_values("ACME", [
            LineItemValue("revenue", "FY", 2025, None, date(2025, 12, 31), 1.0, "resolved", None, ""),
            *(LineItemValue("revenue", "Q", year, quarter, date(year, 3 * quarter, 28), 1.0, "resolved", None, "")
              for year, quarter in quarters)])
    return storage


def stored_steps(points: str) -> list[tuple[str, str | None, str, tuple[str, ...], str]]:
    """Key, agent, outcome, findings and text of each step of the stopped run."""
    steps = [(key, None, "completed", (), "") for key in ("peers.link", "peers.load", "summary")]
    for quarter in REVIEWED:
        name, key = f"calls.{quarter}", f"calls/{quarter}"
        fact = (f"{key}: {FACT_OPEN[quarter]}",) if quarter in FACT_OPEN else ()
        steps.append((f"write.{name}", "call-analyst", "completed", (), ""))
        for number in range(3):
            prose = (f"{key}: 1: clarity: {points} {number}",)
            steps.append((f"review.{name}.{number}.prose-reviewer", "prose-reviewer", "completed", prose, ""))
            steps.append((f"review.{name}.{number}.fact-checker", "fact-checker", "completed",
                          fact if number == 2 else (f"{key}: 1: source: cite it",), ""))
            if number < 2:
                steps.append((f"fix.{name}.{number + 1}", "call-analyst", "completed", (), ""))
        steps.append((f"withhold.{name}", None, "completed", (), key))
    steps.append(("write.calls.FY2025Q3", "call-analyst", "cancelled", (), ""))
    return steps


def stopped_run(runs: InMemoryRunStore, after: Sequence[tuple] = ()) -> int:
    run = runs.create("research", "ACME", {}, 25.0)
    runs.start(run.id)
    for position, (key, agent, outcome, findings, text) in enumerate([*stored_steps("explain the term"), *after]):
        runs.add_steps(run.id, [RunStep(run.id, key, position, key, agent)])
        runs.start_step(run.id, key)
        stored = runs.steps(run.id)[-1]
        runs.finish_step(run.id, key, replace(stored, status="done" if outcome == "completed" else "failed",
                                              outcome=outcome, text=text or None,
                                              conversation=None if agent is None else f"conversation-{key}"))
        runs.set_findings(run.id, key, findings)
    runs.finish(run.id, "cancelled", None, None, None)
    return run.id


def withheld_sections(research: ResearchPorts) -> None:
    for quarter in REVIEWED:
        key = f"calls/{quarter}"
        ResearchService(research).save_section(company="ACME", key=key, body=BODY)
        fact = [f"fact-checker: {key}: {FACT_OPEN[quarter]}"] if quarter in FACT_OPEN else []
        withhold_named(research, "ACME", (key,), [f"prose-reviewer: {key}: 1: clarity: explain the term 2", *fact])


def research_over(storage: InMemoryStorage) -> ResearchPorts:
    return ResearchPorts(InMemoryResearchStore(), storage, store_figure_sources, lambda: datetime.now(UTC),
                         lambda company: range(200), FakeVerdictInputs())


def continued(runs, storage, jobs, research: ResearchPorts, runner: Writers, run_id: int) -> None:
    work = ResearchWork(
        link_peers=lambda company, peers: "", await_peer_loads=lambda company: "", peers_of=lambda company: (),
        latest_quarters=lambda company: QUARTERS, panels=lambda company: (),
        withhold=partial(withhold_named, research), close=partial(close_named, research),
        states=partial(section_states, research))
    plan = ResearchPlan(work, CloseGapsPlan(lambda ticker: {"line_items": [], "breakdowns": []},
                                            lambda company: (), lambda ticker: "complete"))
    service = RunService(RunPorts(runs, storage, jobs, (plan,), 50, "subscription"))
    engine = RunEngine(EnginePorts(runs, runner, FakeAgentDefinitions(*AGENTS), 1), {plan.kind: plan})
    service.continue_run(run_id=run_id, budget_usd=None)
    JobRunner(jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()


def test_a_stopped_run_goes_on_under_the_new_rule_without_writing_or_reviewing_again():
    storage, runs, jobs = stored_company(), InMemoryRunStore(), InMemoryJobQueue()
    research = research_over(storage)
    withheld_sections(research)
    run_id = stopped_run(runs)
    runner = Writers(runs, storage, research)

    continued(runs, storage, jobs, research, runner, run_id)

    run = RunService(RunPorts(runs, storage, jobs, (), 50, "subscription")).run(run_id=run_id)
    sections = {section.key: section for section in research.research.sections("ACME")}
    assert run["status"] == "completed"
    of_reviewed = [task.step for task in runner.tasks if any(quarter in task.step for quarter in REVIEWED)]
    assert sorted(of_reviewed) == ["check.calls.FY2026Q1.0", "check.calls.FY2026Q3.0",
                                   "cut.calls.FY2026Q1", "cut.calls.FY2026Q3"]
    assert [sections[f"calls/{quarter}"].status for quarter in REVIEWED] == ["passed"] * 4
    assert [sections[f"calls/{quarter}"].body for quarter in REVIEWED] == [CUT_BODY, BODY, CUT_BODY, BODY]
    assert sections["calls/FY2026Q2"].findings == ()
    assert sections["calls/FY2026Q2"].fields["open_points"] == [
        {"rule": "clarity", "line": 1, "text": "explain the term 2"}]
    assert sections["calls/FY2026Q3"].findings == ()
    assert {"write.calls.FY2025Q3", "write.call_trends", "write.business", "write.management"} <= {
        task.step for task in runner.tasks}
    assert "Open prose points: 4." in run["result"].splitlines()
    assert run["result"].splitlines()[2:5] == [
        "Cut, or given a source, for these findings:", f"calls/FY2026Q3: {FACT_OPEN['FY2026Q3']}",
        f"calls/FY2026Q1: {FACT_OPEN['FY2026Q1']}"]


def cut_by_the_old_version(subject: str, writer: str, keys: tuple[str, ...]) -> list[tuple]:
    """The steps of a subject that was cut and then stopped, before a cut was read for sense."""
    findings = tuple(f"{key}: 1: source: not in the call" for key in keys)
    return [
        (f"write.{subject}", writer, "completed", (), ""),
        *((f"review.{subject}.{number}.{reviewer}", reviewer, "completed",
           findings if reviewer == "fact-checker" else (), "")
          for number in range(3) for reviewer in ("prose-reviewer", "fact-checker")),
        *((f"fix.{subject}.{number}", writer, "completed", (), "") for number in (1, 2)),
        (f"withhold.{subject}", None, "completed", (), ", ".join(keys)),
        (f"cut.{subject}", writer, "completed", (), ""),
    ]


def left_by_the_old_version(research: ResearchPorts, run_id: int, key: str, cut_saved: bool) -> None:
    saved_by_run(research, run_id, "cut", key, BODY)
    if not cut_saved:
        [section] = [each for each in research.research.sections("ACME") if each.key == key]
        research.research.save_section(replace(
            section, status="has_findings", findings=(Finding("source", 1, "not in the call"),)))


@pytest.mark.parametrize(("subject", "writer", "saved_by_the_cut", "never_saved", "reported"), [
    ("competitors", "competitor-analyst", (), ("competitors",), "competitors"),
    ("management", "management-analyst", ("management",), ("capital_allocation",), "management"),
])
def test_a_repair_passes_no_section_an_old_cut_never_saved(subject, writer, saved_by_the_cut, never_saved, reported):
    storage, runs, jobs = stored_company(), InMemoryRunStore(), InMemoryJobQueue()
    research = research_over(storage)
    keys = (*saved_by_the_cut, *never_saved)
    run_id = stopped_run(runs, cut_by_the_old_version(subject, writer, keys))
    for key in keys:
        left_by_the_old_version(research, run_id, key, key in saved_by_the_cut)
    runner = Writers(runs, storage, research,
                     {f"check.{subject}.0": f"{reported}: 1: broken: no subject"})

    continued(runs, storage, jobs, research, runner, run_id)

    sections = {section.key: section for section in research.research.sections("ACME")}
    assert f"repair.{subject}" in [task.step for task in runner.tasks]
    assert [sections[key].status for key in never_saved] == ["has_findings"] * len(never_saved)
    assert [sections[key].status for key in saved_by_the_cut] == ["passed"] * len(saved_by_the_cut)
