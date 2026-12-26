from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from functools import partial

from port_contracts.projection_store import node, nodes_of, projection, save
from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryProjectionStore,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
)
import pytest

from solidus.app.runtime import projection_changed_at
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company, FigureAddress
from solidus.projections.usecases.facade import proposal_problems
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import ProposeProjectionPlan
from solidus.runs.ports.facade import AgentDefinition, RunRefused
from solidus.runs.usecases.facade import RunPorts, RunService

ANALYST = AgentDefinition("projection-analyst", "Projects.", "You project.", (), "large", "high", False)
ALFA = "ALFA"
TYPED_IN = "revenue is typed in; compute it from the figures that drive it"


def complete():
    nodes = (
        node("stores", reported=FigureAddress(ALFA, "kpi", "stores", "FY")),
        node("sales_per_store"),
        node("revenue", formula="stores * sales_per_store"),
        *(each for each in nodes_of() if each.name != "revenue"),
    )
    saved = projection(nodes=nodes, cases=("bull", "base", "bear"), stores=10.0, sales_per_store=100.0)
    basis = {each.name: "Stores open." for each in nodes if each.formula is None}
    return replace(saved, lens="value", rationale="Sales grow.", basis=basis)


def typed_in():
    held = complete()
    revenue = node("revenue", reported=FigureAddress(ALFA, "line_item", "revenue", "FY"))
    tree = replace(held.tree, nodes=(revenue, *(each for each in held.tree.nodes if each.name not in (
        "revenue", "stores", "sales_per_store"))))
    return replace(held, tree=tree, basis={**held.basis, "revenue": "Stores open."})


class Analyst(FakeAgentRunner):
    """Stores the next of its proposals at each task."""

    def __init__(self, store, *proposals) -> None:
        super().__init__(Say("saved"))
        self._store, self._proposals = store, list(proposals)

    def run(self, task, on_event, cancelled):
        save(self._store, replace(self._proposals.pop(0), changed_at=datetime.now(UTC)))
        return super().run(task, on_event, cancelled)


class World:
    def __init__(self, researched=True) -> None:
        self.projections = InMemoryProjectionStore()
        self.plan = ProposeProjectionPlan(
            partial(proposal_problems, self.projections),
            lambda company: None if researched else f"{company} is not researched; run research first",
            partial(projection_changed_at, self.projections))
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company(ALFA, "0000000002", ALFA, "1231"))
            store.mark_loaded(ALFA, datetime.now(UTC))

    @property
    def service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))

    def work(self, runner) -> dict:
        run_id = self.service.start_run(kind="propose_projection", company="alfa", request={}, budget_usd=None)["id"]
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(ANALYST), 3),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        steps = {step.key: step.status for step in self.runs.steps(run_id)}
        return {**self.service.run(run_id=run_id), "step_statuses": steps}


def test_a_complete_proposal_ends_the_run():
    world = World()
    analyst = Analyst(world.projections, complete())

    run = world.work(analyst)

    assert (run["status"], run["result"], run["budget_usd"]) == ("completed", "projection proposed", 5.0)
    assert run["step_statuses"] == {"propose": "done", "confirm": "done"}
    assert [task.input for task in analyst.tasks] == ["Company: ALFA\nTask: propose"]


def test_a_refused_tree_is_returned_to_the_agent_once():
    world = World()
    analyst = Analyst(world.projections, typed_in(), complete())

    run = world.work(analyst)

    assert (run["status"], run["result"]) == ("completed", "projection proposed")
    assert [task.input for task in analyst.tasks] == ["Company: ALFA\nTask: propose", f"Task: fix\n{TYPED_IN}"]
    assert [task.conversation for task in analyst.tasks] == [None, "conversation-1"]
    assert run["step_statuses"] == {"propose": "done", "confirm": "done", "fix": "done"}


def test_problems_after_the_fix_fail_the_run_with_every_problem():
    world = World()
    left = replace(typed_in(), lens=None)
    analyst = Analyst(world.projections, typed_in(), left)

    run = world.work(analyst)

    assert run["status"] == "failed"
    assert run["error"] == f"step confirm failed: the projection has no lens; {TYPED_IN}"
    assert len(analyst.tasks) == 2


def test_a_company_without_research_is_refused_at_the_start():
    with pytest.raises(RunRefused) as refusal:
        World(researched=False).work(FakeAgentRunner())

    assert list(refusal.value.reasons) == ["ALFA is not researched; run research first"]


def test_an_existing_projection_is_updated_not_proposed():
    world = World()
    save(world.projections, complete())
    analyst = Analyst(world.projections, complete())

    world.work(analyst)

    assert [task.input for task in analyst.tasks] == ["Company: ALFA\nTask: update"]


def test_an_update_that_saves_nothing_does_not_end_as_proposed():
    world = World()
    save(world.projections, complete())

    run = world.work(FakeAgentRunner(Say("nothing saved")))

    assert (run["status"], run["result"]) == ("completed", "projection unchanged: this run saved nothing")


def test_the_problems_are_not_read_before_the_proposal_is_done():
    def problems(company):
        raise AssertionError("read too early")

    plan = ProposeProjectionPlan(problems, lambda company: None, lambda company: None)

    propose, confirm = plan.steps({"company": ALFA}, {})

    assert (propose.key, confirm.key, confirm.after) == ("propose", "confirm", ("propose",))
