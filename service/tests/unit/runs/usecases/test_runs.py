import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from fakes import (
    Call,
    Fail,
    FakeAgentDefinitions,
    FakeAgentRunner,
    InMemoryJobQueue,
    InMemoryRunStore,
    InMemoryStorage,
    Say,
    Spend,
    WaitForCancel,
)
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import calling_run, Company, Job, RunCaller
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.ports.facade import (
    AgentDefinition,
    AgentEvent,
    AgentResult,
    AgentTask,
    BadAgentDefinition,
    ModelUsage,
    OutsideRunScope,
    RunRefused,
    RunStep,
    UnknownRun,
)
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
COLLECTOR = AgentDefinition("data-collector", "Collects.", "You collect.", ("read_data",), "small", "low", False)
WRITER = AgentDefinition("writer", "Writes.", "You write.", (), "large", "high", True)
REQUEST = {"agent": "data-collector", "input": "Read revenue."}
SMALL = ModelUsage("small-model", 10, 20, 30, 40)
LARGE = ModelUsage("large-model", 1, 2, 3, 4)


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
        return RunService(RunPorts(self.runs, self.storage, self.jobs, (SingleAgentPlan(self.definitions),),
                                   self.budget_limit_usd, self.agent_auth))

    def store_company(self, ticker: str, loaded: bool = True) -> None:
        with closing(self.storage.open()) as store:
            store.register_company(Company(ticker, "0000000002", ticker, "1231"))
            if loaded:
                store.mark_loaded(ticker, NOW)

    def start(self, budget_usd: float | None = None, company: str = "ACME", **request) -> dict:
        return self.service.start_run(kind="single_agent", company=company, request={**REQUEST, **request},
                                      budget_usd=budget_usd)

    def lane(self, runner) -> JobRunner:
        engine = RunEngine(EnginePorts(self.runs, runner, self.definitions, 3),
                           {"single_agent": SingleAgentPlan(self.definitions)})
        return JobRunner(self.jobs, ("agent_run",), {"agent_run": engine.execute}, engine.fail_interrupted)

    def work(self, runner) -> Job:
        """Works the next run, and answers with its job."""
        assert self.lane(runner).work_next()
        return self.jobs.get(self.runs.list(None, None, False, 1, 0)[0][0].job_id)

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
            "estimated_usd": 0.0, "usage": [], "steps": [], "cancel_requested": False, "created_at": run["created_at"],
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


class TestUsage:
    def read(self, world, **changes) -> dict:
        return world.service.read_usage(**{"company": None, "limit": 50, "offset": 0, **changes})

    def test_a_refused_usage_read_lists_every_reason(self, world):
        with pytest.raises(RunRefused) as refused:
            self.read(world, company="not a ticker", limit=500, offset=-1)
        assert refused.value.reasons == (
            "limit must be between 1 and 100",
            "offset must be 0 or more",
            "not a ticker is not a valid ticker symbol",
        )
        with pytest.raises(RunRefused) as refused:
            self.read(world, limit=0)
        assert refused.value.reasons == ("limit must be between 1 and 100",)

    def test_usage_of_an_unknown_company_is_refused(self, world):
        with pytest.raises(RunRefused) as refused:
            self.read(world, company="nope")
        assert refused.value.reasons == (
            "NOPE is not a company the service knows; list them with list_companies",)

    def test_usage_is_read_for_one_company_or_for_all(self, world):
        world.store_company("BETA", loaded=False)
        first = world.start()["id"]

        assert [run["run_id"] for run in self.read(world, company="acme")["runs"]] == [first]
        assert self.read(world, company="acme")["company"] == "ACME"
        assert self.read(world, company="BETA")["runs"] == []
        assert self.read(world)["company"] is None
        assert self.read(world)["estimate_note"] == world.service.run(run_id=first)["estimate_note"]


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


class Runner:
    """Answers every task with what `play` returns."""

    def __init__(self, play: Callable[..., AgentResult]) -> None:
        self.run = play


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.001)


class TestWorking:
    def test_a_started_run_is_executed_and_keeps_its_result(self, world):
        run_id = world.start(budget_usd=1.5, conversation="conversation-1")["id"]
        runner = FakeAgentRunner(Say("Reading."), Call("read_data", "{}", "3 rows"), Spend(SMALL, 0.25), Say("Done."))

        job = world.work(runner)

        assert runner.tasks == [AgentTask(run_id, "agent", "data-collector", "You collect.", "Read revenue.",
                                          ("read_data",), False, "small", "low", 1.5, "conversation-1")]
        run = world.service.run(run_id=run_id)
        assert (run["status"], run["status_label"], run["error"]) == ("completed", "done", None)
        assert (run["result"], run["conversation"], run["estimated_usd"]) == ("Done.", "conversation-1", 0.25)
        assert run["started_at"] is not None and run["finished_at"] is not None
        assert (job.status, job.error) == ("done", None)
        spent = {"usage": [{"model": "small-model", "input_tokens": 10, "output_tokens": 20, "cache_read_tokens": 30,
                            "cache_write_tokens": 40}], "estimated_usd": 0.25}
        events, _ = world.runs.events(run_id, 0, 100)
        assert [(event.step, event.kind, event.payload) for event in events] == [
            (None, "run_started", {}),
            ("agent", "step_started", {"agent": "data-collector", "label": "agent"}),
            ("agent", "text", {"text": "Reading."}),
            ("agent", "tool_call", {"tool": "read_data", "text": "{}"}),
            ("agent", "tool_result", {"tool": "read_data", "text": "3 rows", "failed": False}),
            ("agent", "usage", spent),
            ("agent", "text", {"text": "Done."}),
            ("agent", "step_finished", {"outcome": "completed", "error": None, "estimated_usd": 0.25}),
            (None, "run_finished", {"outcome": "completed", "error": None}),
        ]

    def test_usage_is_summed_per_model(self, world):
        def play(task, on_event, cancelled):
            return AgentResult("", "completed", None, (SMALL, LARGE, SMALL), 0.5, None)

        run_id = world.start()["id"]
        world.work(Runner(play))

        run = world.runs.get(run_id)
        assert run.usage == (ModelUsage("small-model", 20, 40, 60, 80), LARGE)
        assert run.estimated_usd == 0.5

    def test_usage_is_stored_while_the_run_works(self, world):
        seen = []

        def play(task, on_event, cancelled):
            on_event(AgentEvent("usage", usage=(SMALL,), estimated_usd=0.1))
            on_event(AgentEvent("usage", usage=(SMALL, LARGE)))
            run = world.runs.get(task.run_id)
            seen.append((run.status, run.usage, run.estimated_usd))
            return AgentResult("", "completed", None, (SMALL, LARGE), 0.3, None)

        world.start()
        world.work(Runner(play))

        assert seen == [("running", (SMALL, LARGE), 0.1)]

    def test_a_run_at_its_budget_ends_budget_reached(self, world):
        run_id = world.start(budget_usd=0.5)["id"]

        job = world.work(FakeAgentRunner(Spend(SMALL, 0.5), Say("Never said.")))

        run = world.service.run(run_id=run_id)
        assert (run["status"], run["status_label"], run["error"]) == ("budget_reached", "budget reached", None)
        assert job.status == "done"

    def test_a_finished_task_that_spent_the_budget_ends_budget_reached(self, world):
        run_id = world.start(budget_usd=0.5)["id"]

        world.work(Runner(lambda *_: AgentResult("Done.", "completed", None, (SMALL,), 0.6, None)))

        run = world.runs.get(run_id)
        assert (run.status, run.result) == ("budget_reached", "Done.")

    def test_a_failed_run_carries_its_reason_and_fails_its_job(self, world):
        run_id = world.start()["id"]

        job = world.work(FakeAgentRunner(Spend(SMALL, 0.1), Fail("the limit of the subscription is reached")))

        run = world.runs.get(run_id)
        assert (run.status, run.error) == ("failed", "step agent failed: the limit of the subscription is reached")
        assert (run.usage, run.estimated_usd) == ((SMALL,), 0.1)
        assert (job.status, job.error) == ("failed", run.error)

    def test_a_runner_that_breaks_fails_the_run_and_its_job(self, world):
        def play(*_):
            raise RuntimeError("boom")

        run_id = world.start()["id"]
        job = world.work(Runner(play))

        assert (world.runs.get(run_id).status, world.runs.get(run_id).error) == (
            "failed", "step agent failed: internal error: RuntimeError: boom")
        assert (job.status, job.error) == ("failed", "step agent failed: internal error: RuntimeError: boom")
        assert world.event_kinds(run_id)[-1] == "run_finished"


class TestStopping:
    def test_cancelling_from_the_api_stops_the_run_in_the_worker(self, world):
        run_id = world.start()["id"]
        runner = FakeAgentRunner(Spend(SMALL, 0.1), WaitForCancel(), Say("Never said."))
        worker = threading.Thread(target=world.lane(runner).work_next, daemon=True)
        worker.start()
        wait_until(lambda: "usage" in world.event_kinds(run_id))

        world.service.cancel_run(run_id=run_id)
        worker.join(timeout=5)

        assert not worker.is_alive()
        run = world.runs.get(run_id)
        assert (run.status, run.error, run.estimated_usd) == ("cancelled", None, 0.1)
        assert world.jobs.get(run.job_id).status == "done"
        assert world.event_kinds(run_id).count("run_finished") == 1

    def test_a_cancelled_queued_run_starts_no_agent(self, world):
        run_id = world.start()["id"]
        world.service.cancel_run(run_id=run_id)
        runner = FakeAgentRunner(Say("Never said."))

        job = world.work(runner)

        assert (runner.tasks, job.status) == ([], "done")
        assert (world.runs.get(run_id).status, world.event_kinds(run_id)) == ("cancelled", ["run_finished"])

    def test_a_run_cancelled_as_it_is_claimed_starts_no_agent(self, world):
        run_id = world.start()["id"]
        world.runs.request_cancel(run_id)
        runner = FakeAgentRunner(Say("Never said."))

        job = world.work(runner)

        assert (runner.tasks, job.status, world.runs.get(run_id).status) == ([], "done", "cancelled")

    def test_an_interrupted_job_fails_its_run(self, world):
        run_id, waiting_id = world.start()["id"], world.start()["id"]
        world.jobs.claim(("agent_run",))
        world.runs.start(run_id)

        recovered = world.lane(FakeAgentRunner()).recover_interrupted()

        assert recovered == 1
        run = world.runs.get(run_id)
        assert (run.status, run.error) == ("failed", "interrupted by a restart")
        assert world.jobs.get(run.job_id).status == "failed"
        assert world.event_kinds(run_id) == ["run_finished"]
        assert world.runs.get(waiting_id).status == "queued"

    def test_an_interrupted_job_leaves_other_jobs_and_ended_runs_alone(self, world):
        run_id = world.start()["id"]
        world.jobs.enqueue("load_company", "ACME", {})
        world.jobs.claim(("agent_run",))
        world.jobs.claim(("load_company",))
        world.service.cancel_run(run_id=run_id)

        assert world.lane(FakeAgentRunner()).recover_interrupted() == 2
        assert (world.runs.get(run_id).status, world.event_kinds(run_id)) == ("cancelled", ["run_finished"])


class TestWriting:
    @pytest.fixture
    def run_id(self, world) -> int:
        run_id = world.start()["id"]
        world.runs.start(run_id)
        return run_id

    def link_peers(self, world, *peers: str) -> None:
        with closing(world.storage.open()) as store:
            for peer in peers:
                store.link_peer("ACME", peer)

    def allow(self, world, run_id: int, company: str) -> None:
        RunScope(world.runs, world.storage).allow_write(run_id=run_id, step="agent", company=company)

    def refusal(self, world, run_id: int, company: str) -> str:
        with pytest.raises(OutsideRunScope) as refused:
            self.allow(world, run_id, company)
        return str(refused.value)

    def test_a_write_for_the_runs_own_company_is_allowed(self, world, run_id):
        self.allow(world, run_id, "acme")

    def test_a_write_for_another_company_is_refused_and_names_the_runs_company(self, world, run_id):
        assert self.refusal(world, run_id, "beta") == (
            "run 1 works on ACME and may write only to it and its linked peers (none); BETA is neither")

        self.link_peers(world, "GAMA", "DELT")

        assert self.refusal(world, run_id, "BETA") == (
            "run 1 works on ACME and may write only to it and its linked peers (DELT, GAMA); BETA is neither")

    def test_a_write_for_a_linked_peer_is_allowed(self, world, run_id):
        self.link_peers(world, "BETA")

        self.allow(world, run_id, "beta")

    def test_a_write_from_a_run_that_ended_is_refused(self, world, run_id):
        world.runs.finish(run_id, "completed", None, None, None)

        assert self.refusal(world, run_id, "ACME") == "run 1 is not running, so its tools no longer write"

    def test_a_write_from_a_run_that_has_not_started_is_refused(self, world):
        waiting_id = world.start()["id"]

        assert self.refusal(world, waiting_id, "ACME") == "run 1 is not running, so its tools no longer write"

    def test_a_write_from_an_unknown_run_is_refused(self, world):
        with pytest.raises(UnknownRun, match="no run 9"):
            self.allow(world, 9, "ACME")


class OtherKind:
    kind = "research"
    default_budget_usd = 2.0

    def refusals(self, company: str, request) -> list[str]:
        return []


class SlowRunStore(InMemoryRunStore):
    def create(self, *args, **kwargs):
        time.sleep(0.05)
        return super().create(*args, **kwargs)


@contextmanager
def inside_run(run_id: int) -> Iterator[None]:
    token = calling_run.set(RunCaller(run_id, "agent"))
    try:
        yield
    finally:
        calling_run.reset(token)


class TestStartingFromARun:
    def service(self, world, *others) -> RunService:
        return RunService(RunPorts(world.runs, world.storage, world.jobs, (SingleAgentPlan(world.definitions), *others),
                                   world.budget_limit_usd, world.agent_auth))

    def research(self, service: RunService) -> dict:
        return service.start_run(kind="research", company="ACME", request={}, budget_usd=None)

    def test_a_run_started_inside_a_run_records_its_caller(self, world):
        service = self.service(world, OtherKind())

        with inside_run(world.start()["id"]):
            started = self.research(service)

        assert world.runs.get(started["id"]).started_by == 1
        assert "started_by" not in started

    def test_an_agent_cannot_start_a_single_agent_run(self, world):
        caller = world.start()["id"]

        with inside_run(caller):
            assert refusals(world) == ("an agent cannot start a single_agent run; no other kind of run exists yet",)
            with pytest.raises(RunRefused) as refused:
                self.service(world, OtherKind()).start_run(
                    kind="single_agent", company="ACME", request=REQUEST, budget_usd=None)

        assert refused.value.reasons == ("an agent cannot start a single_agent run; use one of research",)
        assert world.runs.started_by(caller) == []

    def test_a_second_run_from_one_caller_is_refused(self, world):
        service = self.service(world, OtherKind())
        caller = world.start()["id"]

        with inside_run(caller):
            first = self.research(service)
            with pytest.raises(RunRefused) as refused:
                self.research(service)

        assert refused.value.reasons == (
            f"this reply already started run {first['id']}; the owner asks again in a new message",)
        assert [run.id for run in world.runs.started_by(caller)] == [first["id"]]

    def test_two_starts_at_once_from_one_caller_start_one_run(self, world):
        world.runs = SlowRunStore()
        service = self.service(world, OtherKind())

        def start(_) -> bool:
            with inside_run(1):
                try:
                    self.research(service)
                except RunRefused:
                    return False
                return True

        world.start()
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(start, range(2))) == [False, True]
        assert len(world.runs.started_by(1)) == 1

    def test_the_owner_starts_any_number(self, world):
        service = self.service(world, OtherKind())

        started = [world.start(), world.start(), self.research(service), self.research(service)]

        assert [world.runs.get(run["id"]).started_by for run in started] == [None] * 4


class TestReportingFindings:
    @pytest.fixture
    def run_id(self, world) -> int:
        run_id = world.start()["id"]
        world.runs.start(run_id)
        world.runs.add_steps(run_id, [RunStep(run_id, key, position, key, "checker")
                                      for position, key in enumerate(("review.0", "review.1"))])
        return run_id

    def report(self, world, run_id: int, findings: list[str], step: str = "review.0") -> dict:
        return RunScope(world.runs, world.storage).report_findings(run_id=run_id, step=step, findings=findings)

    def test_findings_are_recorded_on_the_calling_step(self, world, run_id):
        assert self.report(world, run_id, ["Too long.", "x" * 500], "review.1") == {"recorded": 2}

        other, step = world.runs.steps(run_id)
        assert (step.findings, step.reported) == (("Too long.", "x" * 500), True)
        assert (other.findings, other.reported) == ((), False)
        [event] = world.runs.events(run_id, 0, 10)[0]
        assert (event.step, event.kind, event.payload) == (
            "review.1", "findings", {"findings": ["Too long.", "x" * 500]})

    def test_reporting_again_replaces_the_findings(self, world, run_id):
        self.report(world, run_id, ["Too long.", "Too vague."])

        assert self.report(world, run_id, []) == {"recorded": 0}
        assert (world.runs.steps(run_id)[0].findings, world.runs.steps(run_id)[0].reported) == ((), True)

    @pytest.mark.parametrize("findings", [["Too long."] * 51, ["x" * 501], ["Too long.", " "], "Too long.", [3]])
    def test_findings_that_are_no_short_list_of_sentences_are_refused(self, world, run_id, findings):
        with pytest.raises(RunRefused) as refused:
            self.report(world, run_id, findings)

        assert refused.value.reasons == (
            "findings must be a list of at most 50 sentences, each of at most 500 characters",)
        assert not world.runs.steps(run_id)[0].reported

    def test_a_run_that_ended_takes_no_findings(self, world, run_id):
        world.runs.finish(run_id, "cancelled", None, None, None)

        with pytest.raises(OutsideRunScope, match="run 1 is not running, so its tools no longer write"):
            self.report(world, run_id, ["Too long."])


class TestContinuing:
    def ended(self, world, status: str, estimated_usd: float = 0.5, budget_usd: float = 2) -> int:
        run_id = world.start(budget_usd=budget_usd)["id"]
        world.jobs.claim(("agent_run",))
        world.runs.start(run_id)
        world.runs.set_usage(run_id, (SMALL,), estimated_usd)
        world.runs.finish(run_id, status, "broke" if status == "failed" else None, None, None)
        return run_id

    def refusal(self, world, run_id: int, budget_usd: float | None = None) -> tuple[str, ...]:
        before = world.runs.get(run_id)
        with pytest.raises(RunRefused) as refused:
            world.service.continue_run(run_id=run_id, budget_usd=budget_usd)
        assert world.runs.get(run_id) == before
        return refused.value.reasons

    @pytest.mark.parametrize("status", ["failed", "cancelled"])
    def test_a_continued_run_is_queued_with_a_new_job(self, world, status):
        run_id = self.ended(world, status)
        first_job = world.runs.get(run_id).job_id

        run = world.service.continue_run(run_id=run_id, budget_usd=None)

        assert (run["id"], run["status"], run["error"], run["budget_usd"], run["estimated_usd"]) == (
            run_id, "queued", None, 2, 0.5)
        job = world.jobs.get(world.runs.get(run_id).job_id)
        assert job.id != first_job
        assert (job.kind, job.company, job.payload, job.status) == ("agent_run", "ACME", {"run_id": run_id}, "queued")
        [ended, event] = world.runs.events(run_id, 0, 10)[0]
        assert ended.kind == "run_finished"
        assert (event.step, event.kind, event.payload) == (None, "run_continued", {"budget_usd": 2})

    def test_a_further_amount_is_added_to_what_the_run_used(self, world):
        run_id = self.ended(world, "failed")

        assert world.service.continue_run(run_id=run_id, budget_usd=3)["budget_usd"] == 3.5

    def test_a_run_at_its_budget_is_continued_only_with_a_further_amount(self, world):
        run_id = self.ended(world, "budget_reached", estimated_usd=2.1)

        assert self.refusal(world, run_id) == (
            "run 1 ended at its budget of $2; pass budget_usd, the further amount it may use",)
        run = world.service.continue_run(run_id=run_id, budget_usd=1)
        assert (run["status"], run["budget_usd"]) == ("queued", 3.1)

    def test_a_failed_run_with_nothing_left_needs_a_further_amount_too(self, world):
        run_id = self.ended(world, "failed", estimated_usd=2)

        assert self.refusal(world, run_id) == (
            "run 1 ended at its budget of $2; pass budget_usd, the further amount it may use",)

    @pytest.mark.parametrize("budget", [0, -1, 49.6, float("nan"), float("inf")])
    def test_a_further_amount_outside_the_limit_is_refused(self, world, budget):
        run_id = self.ended(world, "budget_reached")

        assert self.refusal(world, run_id, budget) == (
            "budget_usd must be above 0, and the run's budget at most 50, the limit set by RESEARCH_RUN_BUDGET_USD",)

    def test_a_completed_run_cannot_be_continued(self, world):
        run_id = self.ended(world, "completed")

        assert self.refusal(world, run_id, 1) == (
            "run 1 is completed; only a failed, cancelled or budget-reached run can be continued",)

    def test_a_run_that_still_works_cannot_be_continued(self, world):
        run_id = world.start()["id"]

        assert self.refusal(world, run_id) == (
            "run 1 is queued; only a failed, cancelled or budget-reached run can be continued",)

    def test_an_unknown_run_cannot_be_continued(self, world):
        with pytest.raises(UnknownRun, match="no run 9"):
            world.service.continue_run(run_id=9, budget_usd=None)
