from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from fakes import FakeAgentDefinitions, InMemoryJobQueue, InMemoryRunStore, InMemoryStorage
from solidus.kernel.facade import Company
from solidus.runs.ports.facade import AgentDefinition, BadAgentDefinition, RunRefused, UnknownRun
from solidus.runs.usecases.facade import RunPorts, RunService, SingleAgent

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
COLLECTOR = AgentDefinition("data-collector", "Collects.", "You collect.", ("read_data",), "small", "low", False)
WRITER = AgentDefinition("writer", "Writes.", "You write.", (), "large", "high", True)
REQUEST = {"agent": "data-collector", "input": "Read revenue."}


@dataclass
class World:
    runs: InMemoryRunStore = field(default_factory=InMemoryRunStore)
    storage: InMemoryStorage = field(default_factory=InMemoryStorage)
    jobs: InMemoryJobQueue = field(default_factory=InMemoryJobQueue)
    definitions: FakeAgentDefinitions = field(default_factory=lambda: FakeAgentDefinitions(COLLECTOR, WRITER))
    budget_limit_usd: float = 50
    agent_auth: str = "subscription"

    @property
    def service(self) -> RunService:
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (SingleAgent(self.definitions),),
                                   self.budget_limit_usd, self.agent_auth))

    def store_company(self, ticker: str, loaded: bool = True) -> None:
        with closing(self.storage.open()) as store:
            store.register_company(Company(ticker, "0000000002", ticker, "1231"))
            if loaded:
                store.mark_loaded(ticker, NOW)

    def start(self, budget_usd: float | None = None, company: str = "ACME", **request) -> dict:
        return self.service.start_run(kind="single_agent", company=company, request={**REQUEST, **request},
                                      budget_usd=budget_usd)

    def event_kinds(self, run_id: int) -> list[str]:
        return [event.kind for event in self.runs.events(run_id, 0, 100)[0]]


@pytest.fixture
def world() -> World:
    world = World()
    world.store_company("ACME")
    return world


def refusals(world: World, **changes) -> tuple[str, ...]:
    asked = {"kind": "single_agent", "company": "ACME", "request": REQUEST, "budget_usd": None, **changes}
    with pytest.raises(RunRefused) as refused:
        world.service.start_run(**asked)
    return refused.value.reasons


class TestStarting:
    def test_a_started_run_is_queued_with_one_job(self, world):
        run = world.start(company="acme")

        [job] = world.jobs.waiting("ACME")
        assert (job.kind, job.payload, job.status) == ("agent_run", {"run_id": run["id"]}, "queued")
        assert world.runs.get(run["id"]).job_id == job.id
        assert run == {
            "id": 1, "kind": "single_agent", "company": "ACME", "request": REQUEST, "status": "queued",
            "status_label": "waiting", "error": None, "result": None, "conversation": None, "budget_usd": 2,
            "estimated_usd": 0.0, "usage": [], "cancel_requested": False, "created_at": run["created_at"],
            "started_at": None, "finished_at": None, "last_event": 0,
            "estimate_note": "estimated at API list prices; the subscription is not charged per run",
        }

    def test_two_runs_for_one_company_are_two_jobs(self, world):
        first, second = world.start(), world.start()

        assert [job.payload["run_id"] for job in world.jobs.waiting("ACME")] == [first["id"], second["id"]]

    def test_a_refused_start_lists_every_reason(self, world):
        assert refusals(world, kind="opus", company="BETA", budget_usd=51) == (
            "kind opus is not a kind of run; use one of single_agent",
            "BETA is not loaded; load it with request_load first",
            "budget_usd must be above 0 and at most 50, the limit set by RESEARCH_RUN_BUDGET_USD",
        )
        assert refusals(world, request={"agent": "nobody", "input": " "}, budget_usd=0) == (
            "budget_usd must be above 0 and at most 50, the limit set by RESEARCH_RUN_BUDGET_USD",
            "request.agent nobody is not an agent; use one of data-collector, writer",
            "request.input must be text that says what the agent is to do",
        )
        assert (world.runs.list(None, None, False, 10, 0), world.jobs.waiting("ACME")) == (([], 0), [])

    def test_a_company_whose_load_has_not_ended_is_refused(self, world):
        world.store_company("BETA", loaded=False)

        assert refusals(world, company="BETA") == ("BETA is not loaded; load it with request_load first",)

    def test_a_malformed_ticker_is_one_of_the_reasons(self, world):
        assert refusals(world, company="not a ticker", budget_usd=-1) == (
            "not a ticker is not a valid ticker symbol",
            "budget_usd must be above 0 and at most 50, the limit set by RESEARCH_RUN_BUDGET_USD",
        )

    @pytest.mark.parametrize("budget", [float("nan"), float("inf")])
    def test_a_budget_that_is_no_amount_is_refused(self, world, budget):
        assert len(refusals(world, budget_usd=budget)) == 1

    def test_a_request_of_the_wrong_types_is_refused(self, world):
        assert refusals(world, request={"agent": ["writer"], "input": 3, "conversation": 4}) == (
            "request.agent ['writer'] is not an agent; use one of data-collector, writer",
            "request.input must be text that says what the agent is to do",
            "request.conversation must be the conversation of an earlier run, or left out",
        )

    def test_an_agent_whose_definition_is_refused_gives_its_reasons(self, world):
        class Broken(FakeAgentDefinitions):
            def get(self, name):
                raise BadAgentDefinition(["writer.md: tier must be one of small, medium, large", "writer.md: too"])

        world.definitions = Broken(WRITER)

        assert refusals(world, request={"agent": "writer", "input": "Write."}) == (
            "writer.md: tier must be one of small, medium, large", "writer.md: too")

    def test_a_default_budget_never_passes_the_limit(self, world):
        world.budget_limit_usd = 0.5

        assert world.start()["budget_usd"] == 0.5
        assert world.service.list_run_kinds() == {
            "kinds": [{"kind": "single_agent", "default_budget_usd": 0.5}], "budget_limit_usd": 0.5}


class TestReading:
    def test_the_kinds_come_with_their_budgets_and_the_limit(self, world):
        assert world.service.list_run_kinds() == {
            "kinds": [{"kind": "single_agent", "default_budget_usd": 2}], "budget_limit_usd": 50}

    def test_an_estimate_under_an_api_key_says_it_is_not_a_bill(self, world):
        world.agent_auth = "api_key"

        assert world.start()["estimate_note"] == "estimated at API list prices; not a bill"

    def test_runs_are_listed_newest_first_with_how_many_more(self, world):
        first, second, third = (world.start()["id"] for _ in range(3))
        world.service.cancel_run(run_id=second)

        def listed(company=None, active=False, limit=20, offset=0):
            page = world.service.list_runs(company=company, kind=None, active=active, limit=limit, offset=offset)
            return [run["id"] for run in page["runs"]], page["more"]

        assert listed() == ([third, second, first], 0)
        assert listed(company="acme", active=True) == ([third, first], 0)
        assert listed(limit=0, offset=-1) == ([third], 2)

    def test_a_list_is_never_longer_than_its_most(self, world):
        for _ in range(101):
            world.start()
        for _ in range(501):
            world.runs.add_event(1, None, "text", {})

        page = world.service.list_runs(company=None, kind=None, active=False, limit=1000, offset=0)
        events = world.service.run_events(run_id=1, after=0, limit=1000)

        assert (len(page["runs"]), page["more"]) == (100, 1)
        assert (len(events["events"]), events["more"]) == (500, 1)

    def test_events_are_read_after_a_number(self, world):
        run_id = world.start()["id"]
        for text in ("one", "two", "three"):
            world.runs.add_event(run_id, "agent", "text", {"text": text})

        page = world.service.run_events(run_id=run_id, after=1, limit=1)

        [event] = page["events"]
        assert event == {"run_id": run_id, "seq": 2, "at": event["at"], "step": "agent", "kind": "text",
                         "payload": {"text": "two"}}
        assert page["more"] == 1
        assert world.service.run(run_id=run_id)["last_event"] == 3

    def test_an_unknown_run_is_named(self, world):
        for read in (lambda: world.service.run(run_id=9), lambda: world.service.cancel_run(run_id=9),
                     lambda: world.service.run_events(run_id=9, after=0, limit=10)):
            with pytest.raises(UnknownRun, match="no run 9"):
                read()


class TestCancelling:
    def test_cancelling_twice_changes_nothing_further(self, world):
        run_id = world.start()["id"]

        first = world.service.cancel_run(run_id=run_id)
        second = world.service.cancel_run(run_id=run_id)

        assert (first["status"], first["status_label"]) == ("cancelled", "cancelled")
        assert first["finished_at"] is not None
        assert second == first
        [event] = world.runs.events(run_id, 0, 10)[0]
        assert (event.kind, event.payload) == ("run_finished", {"outcome": "cancelled", "error": None})

    def test_a_working_run_is_only_asked_to_stop(self, world):
        run_id = world.start()["id"]
        world.runs.start(run_id)

        cancelled = world.service.cancel_run(run_id=run_id)

        assert (cancelled["status"], cancelled["cancel_requested"]) == ("running", True)
        assert world.event_kinds(run_id) == []
