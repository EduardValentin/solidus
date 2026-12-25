from contextlib import closing
from datetime import UTC, datetime

from fakes import (
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
)
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import Company, KpiDefinition, KpiValue, WrittenPeriod
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import ReadKpisPlan
from solidus.runs.ports.facade import AgentDefinition, AgentResult
from solidus.runs.usecases.facade import RunPorts, RunService

READER = AgentDefinition("kpi-reader", "Reads.", "You read.", ("list_kpis",), "small", "low", False)
QUARTER = WrittenPeriod("Q", 2026, 2)
STORES = KpiDefinition("ACME", "stores_opened", "Stores opened", "Stores opened in the quarter.", "count", "Q",
                       "press_release")
MEMBERS = KpiDefinition("ACME", "members", "Members", "Members at the quarter's end.", "count", "Q", "web")
LAST_STORES = KpiValue("ACME", "stores_opened", 2026, 1, 41.0, "41", "units", "ACME/q1.md", "Stores opened | 41",
                       "sha", None, "Stores opened", 1, "agent")
BY_RULE = "stores_opened, FY2026 Q2: read 43 from ACME/q2.md"


class World:
    """`rule_reads` names the KPIs the rule reads; the others go on waiting."""

    def __init__(self, waiting=(STORES, MEMBERS), rule_reads=()) -> None:
        self.waiting = {definition.name: definition for definition in waiting}
        self.rule_reads = rule_reads
        self.done: list[str] = []
        self.plan = ReadKpisPlan(self._read_by_rule, self._waiting)
        self.runs, self.storage, self.jobs = InMemoryRunStore(), InMemoryStorage(), InMemoryJobQueue()
        with closing(self.storage.open()) as store:
            store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
            store.mark_loaded("ACME", datetime.now(UTC))

    def work(self, runner) -> dict:
        service = RunService(RunPorts(self.runs, self.storage, self.jobs, (self.plan,), 50, "subscription"))
        run_id = service.start_run(kind="read_kpis", company="ACME", request={}, budget_usd=None)["id"]
        engine = RunEngine(EnginePorts(self.runs, runner, FakeAgentDefinitions(READER), 1),
                           {self.plan.kind: self.plan})
        JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted).work_next()
        return {**service.run(run_id=run_id), "steps": self.runs.steps(run_id)}

    def _read_by_rule(self, company: str) -> str:
        self.done.append("rule")
        for name in self.rule_reads:
            del self.waiting[name]
        return BY_RULE

    def _waiting(self, company: str):
        return [(definition, QUARTER, LAST_STORES if definition == STORES else None)
                for definition in self.waiting.values()]


class Reader(FakeAgentRunner):
    """Records the named KPIs, and ends with the given text."""

    def __init__(self, world: World, records: tuple[str, ...] = (), says: str = "Read.") -> None:
        super().__init__()
        self.world, self.records, self.says = world, records, says

    def run(self, task, on_event, cancelled) -> AgentResult:
        self.world.done.append("agent")
        self.tasks.append(task)
        for name in self.records:
            del self.world.waiting[name]
        return AgentResult(self.says, "completed", None, (), 0.0, None)


def test_the_rule_runs_before_the_agent():
    world = World()

    run = world.work(Reader(world))

    assert world.done == ["rule", "agent"]
    assert [(step.key, step.agent) for step in run["steps"]] == [
        ("kpis_by_rule", None), ("kpi_reader", "kpi-reader")]
    assert (run["status"], run["budget_usd"]) == ("completed", 2)


def test_no_agent_runs_when_the_rule_read_everything():
    world = World(waiting=(STORES,), rule_reads=("stores_opened",))
    runner = FakeAgentRunner()

    run = world.work(runner)

    assert runner.tasks == []
    assert [step.key for step in run["steps"]] == ["kpis_by_rule"]
    assert run["result"] == f"{BY_RULE}\nevery KPI has a value for its latest period"


def test_the_agent_is_given_only_the_kpis_the_rule_left():
    world = World(rule_reads=("stores_opened",))
    runner = FakeAgentRunner(Say("Read."))

    world.work(runner)

    assert [task.input for task in runner.tasks] == [
        "ACME\n\nname: members\nlabel: Members\nmeaning: Members at the quarter's end.\nunit: count\n"
        "period: FY2026 Q2\ndocument kind: web"]


def test_the_agent_is_told_where_the_last_value_stood():
    world = World(waiting=(STORES,))
    runner = FakeAgentRunner(Say("Read."))

    world.work(runner)

    assert runner.tasks[0].input.endswith(
        'document kind: press_release\nlast value in: ACME/q1.md, row "Stores opened"')


def test_a_value_the_agent_did_not_find_stays_missing_and_is_named():
    world = World()

    run = world.work(Reader(world, records=("stores_opened",), says="members, FY2026 Q2: not found"))

    assert list(world.waiting) == ["members"]
    assert run["result"] == (
        f"{BY_RULE}\nmembers, FY2026 Q2: not found\nstill missing: members for FY2026 Q2")


def test_the_result_names_what_is_still_missing():
    annual = KpiDefinition("ACME", "countries", "Countries", "Countries served.", "count", "FY", "web")
    plan = ReadKpisPlan(lambda company: "", lambda company: [
        (STORES, QUARTER, None), (MEMBERS, QUARTER, None), (annual, WrittenPeriod("FY", 2025, None), None)])

    assert plan.result({"company": "ACME"}, {}) == (
        "still missing: stores_opened, members for FY2026 Q2\nstill missing: countries for FY2025")


def test_nothing_waiting_ends_with_no_agent_step():
    world = World(waiting=())
    runner = FakeAgentRunner()

    run = world.work(runner)

    assert runner.tasks == []
    assert (run["status"], run["estimated_usd"]) == ("completed", 0)
