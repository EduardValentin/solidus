import json
import threading
import time
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from fakes import (
    FakeAgentDefinitions,
    FakeSecSource,
    InMemoryJobQueue,
    InMemoryProjectionStore,
    InMemoryKpiStore,
    InMemoryResearchStore,
    InMemoryRunStore,
    InMemoryStorage,
)
from fakes.panel_service import seeded_panels
from port_contracts.projection_store import ALFA, projection, save
from solidus.app import runtime
from solidus.app.__main__ import main
from solidus.app.config import PLACEHOLDER_USER_AGENT
from solidus.companies.usecases.facade import CompanyPorts
from solidus.figure_addresses.usecases.facade import store_figure_sources
from solidus.interfaces.worker.facade import run_worker
from solidus.kernel.facade import Company, KpiDefinition, KpiValue, LineItemValue
from solidus.kpis.usecases.facade import KpiPorts
from solidus.projections.usecases.facade import ProjectionSigns, ProjectionVerdictInputs
from solidus.research_items.ports.facade import Finding, Section, Stamp
from solidus.research_items.usecases.facade import ResearchPorts, ResearchSignSource
from solidus.run_plans.ports.facade import StepResult
from solidus.sources.sec.parse.facade import SecParser

COMPOSE_FILE = Path(__file__).parents[4] / "compose.yaml"
TOOL_FILE = COMPOSE_FILE.with_name(".mcp.json")


@pytest.fixture(autouse=True)
def worker_never_runs(monkeypatch):
    def run_worker(*arguments, **options):
        raise AssertionError("the worker ran although its configuration is incomplete")

    monkeypatch.setattr("solidus.interfaces.worker.facade.run_worker", run_worker)
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "stand-in-token")


def test_worker_mode_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "RESEARCH_DATABASE_URL" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_worker_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_the_worker_mode_refuses_a_billed_key(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "ANTHROPIC_API_KEY is set" in captured.err
    assert "sk-not-a-real-key" not in captured.err
    assert len(captured.err.strip().splitlines()) == 1


@pytest.mark.parametrize("auth, reason", [
    ("subscription", "RESEARCH_AGENT_AUTH is subscription but CLAUDE_CODE_OAUTH_TOKEN is not set; "
                     "create one with claude setup-token"),
    ("api_key", "RESEARCH_AGENT_AUTH is api_key but ANTHROPIC_API_KEY is not set"),
])
def test_a_worker_without_its_credential_is_refused(monkeypatch, capsys, auth, reason):
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", auth)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", f"research-data cannot start: {reason}\n")


def test_a_worker_with_an_unknown_agent_runtime_is_refused(monkeypatch, capsys):
    monkeypatch.setenv("RESEARCH_AGENT_RUNTIME", "other")
    assert main(["worker"]) == 2
    assert capsys.readouterr().err == "research-data cannot start: RESEARCH_AGENT_RUNTIME must be claude_sdk\n"


def test_compose_starts_one_worker_of_the_service_image():
    assert COMPOSE_FILE.read_text().count('command: ["worker"]') == 1


def test_the_tool_file_names_the_server_endpoint():
    servers = json.loads(TOOL_FILE.read_text())["mcpServers"]
    assert list(servers) == ["research-data"]
    server = servers["research-data"]
    assert set(server) == {"type", "url"} and server["type"] == "http"
    assert server["url"] == "https://${RESEARCH_TEST_HOST}/investing-research/mcp"


@pytest.fixture
def queue(monkeypatch) -> InMemoryJobQueue:
    queue = InMemoryJobQueue()
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@localhost:1/nowhere")
    monkeypatch.setattr(runtime, "build_job_queue", lambda: queue)
    monkeypatch.setattr(runtime, "load_company", lambda context, job, note: None)
    return queue


def test_the_agent_lane_has_a_handler(queue, monkeypatch):
    worked = []
    monkeypatch.setattr(runtime.RunEngine, "execute", lambda execution, job, note: worked.append(job.kind))
    queue.enqueue("agent_run", "ACME", {"run_id": 1})

    _, agents = runtime.build_worker_lanes()

    assert agents.work_next()
    assert (worked, queue.get(1).status) == (["agent_run"], "done")


def test_the_collection_lane_takes_no_agent_run(queue):
    queue.enqueue("agent_run", "ACME", {"run_id": 1})

    collection, _ = runtime.build_worker_lanes()

    assert not collection.work_next()


def test_a_restarted_worker_fails_the_run_it_was_working(queue, monkeypatch):
    runs = InMemoryRunStore()
    monkeypatch.setattr(runtime, "build_run_store", lambda: runs)
    run = runs.create("single_agent", "ACME", {}, 2.0)
    job = queue.enqueue("agent_run", "ACME", {"run_id": run.id})
    queue.claim(("agent_run",))
    runs.start(run.id)

    # The worker recovers through its first lane only
    runtime.build_worker_lanes()[0].recover_interrupted()

    for ended in (queue.get(job.id), runs.get(run.id)):
        assert (ended.status, ended.error) == ("failed", "interrupted by a restart")


def test_a_load_job_is_worked_while_a_run_works(queue, monkeypatch):
    working, release, stop = threading.Event(), threading.Event(), threading.Event()

    def block(execution, job, note):
        working.set()
        release.wait(10)

    monkeypatch.setattr(runtime.RunEngine, "execute", block)
    lanes = runtime.build_worker_lanes()
    queue.enqueue("agent_run", "ACME", {"run_id": 1})
    worker = threading.Thread(target=run_worker, args=(lanes, stop))
    worker.start()
    try:
        assert working.wait(5)
        load = queue.enqueue("load_company", "ACME", {})
        deadline = time.monotonic() + 5
        while queue.get(load.id).status != "done" and time.monotonic() < deadline:
            time.sleep(0.01)
        assert (queue.get(load.id).status, queue.get(1).status) == ("done", "running")
    finally:
        release.set()
        stop.set()
        worker.join(5)


def kpi_ports(storage: InMemoryStorage, store: InMemoryKpiStore | None = None) -> KpiPorts:
    return KpiPorts(store or InMemoryKpiStore(), storage, lambda company, document: None)


def stores_opened() -> tuple[KpiPorts, InMemoryKpiStore]:
    storage, store = InMemoryStorage(), InMemoryKpiStore()
    with closing(storage.open()) as opened:
        opened.register_company(Company("ACME", "0000000002", "ACME", "1231"))
        opened.mark_loaded("ACME", datetime.now(UTC))
        opened.replace_values("ACME", [
            LineItemValue("revenue", "Q", 2026, quarter, date(2026, 3 * quarter, 28), 100.0, "resolved", None, "")
            for quarter in (1, 2)])
    store.save_definition(KpiDefinition("ACME", "stores_opened", "Stores opened", "Stores opened in the quarter.",
                                        "count", "Q", "web"))
    return kpi_ports(storage, store), store


LAST_VALUE = KpiValue("ACME", "stores_opened", 2026, 1, 41.0, "41", "units", "ACME/web/q1.md", None, "sha", None,
                      None, None, "agent")


def test_the_rule_step_writes_one_line_for_each_waiting_kpi(monkeypatch):
    outcome = {"company": "ACME",
               "read": [{"name": "stores_opened", "period": "FY2026 Q2", "value": 1500000000.0,
                         "document": "ACME/q2.md"}],
               "not_read": [{"name": "members", "period": "FY2026 Q2", "reason": "web documents are not tied to a "
                             "period"}]}
    monkeypatch.setattr(runtime.KpiService, "read_kpis_by_rule", lambda service, company: outcome)

    assert runtime.read_kpis_text(kpi_ports(InMemoryStorage()), "ACME") == (
        "stores_opened, FY2026 Q2: read 1500000000 from ACME/q2.md\n"
        "members, FY2026 Q2: left, web documents are not tied to a period")


def test_the_rule_step_says_when_no_kpi_is_waiting():
    ports, store = stores_opened()
    store.save_value(replace(LAST_VALUE, fiscal_quarter=2))

    assert runtime.read_kpis_text(ports, "ACME") == "No KPI is waiting to be read."


def test_a_waiting_kpi_comes_with_its_last_value():
    ports, store = stores_opened()
    store.save_value(LAST_VALUE)

    ((definition, period, last),) = runtime.waiting_kpis(ports, "ACME")

    assert (definition.name, period.fiscal_quarter, last) == ("stores_opened", 2, LAST_VALUE)


def run_plans(storage: InMemoryStorage, items: InMemoryResearchStore | None = None,
              projections: InMemoryProjectionStore | None = None) -> dict:
    _, panels = seeded_panels()
    projections = projections or InMemoryProjectionStore()
    research = ResearchPorts(items or InMemoryResearchStore(), storage, store_figure_sources, lambda: datetime.now(UTC),
                             lambda company: (), ProjectionVerdictInputs(projections))
    companies = CompanyPorts(FakeSecSource({}), SecParser(), storage, InMemoryJobQueue(),
                             (ResearchSignSource(research), ProjectionSigns(projections)), lambda: datetime.now(UTC))
    return runtime.build_run_plans(FakeAgentDefinitions(), storage,
                                   kpi_ports(storage), research, companies, panels, projections, lambda ticker: "complete")


def test_the_research_and_judgment_kinds_are_known():
    plans = run_plans(InMemoryStorage())

    assert (plans["research"].default_budget_usd, plans["judgment"].default_budget_usd) == (25.0, 2.0)


def test_a_projection_is_proposed_only_for_a_researched_company():
    proposing = run_plans(InMemoryStorage())["propose_projection"]

    assert proposing.default_budget_usd == 5.0
    assert proposing.refusals("NONE", {}) == ["NONE is not researched; run research first"]


def test_a_quarter_update_is_refused_with_the_reason_of_its_preview():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
    updating = run_plans(storage)["quarter_update"]

    assert updating.default_budget_usd == 5.0
    for company in ("ACME", "NONE", "not a ticker"):
        assert updating.refusals(company, {}) == []
    with closing(storage.open()) as store:
        store.mark_loaded("ACME", datetime.now(UTC))
    assert updating.refusals("ACME", {}) == ["ACME has no research yet; start a research run first"]


def test_a_judgment_on_an_unknown_company_adds_no_reason_of_its_own():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
    judgment = run_plans(storage)["judgment"]

    for company in ("ACME", "NONE", "not a ticker"):
        assert judgment.refusals(company, {"target": "nonsense"}) == []
    with closing(storage.open()) as store:
        store.mark_loaded("ACME", datetime.now(UTC))
    assert judgment.refusals("ACME", {"target": "nonsense"})


def test_closing_gaps_passes_over_a_peer_that_is_not_loaded():
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        for number, ticker in enumerate(("ACME", "BETA", "GAMA")):
            store.register_company(Company(ticker, f"000000000{number}", ticker, "1231"))
        for ticker in ("ACME", "BETA"):
            store.mark_loaded(ticker, datetime.now(UTC))
        for peer in ("BETA", "GAMA"):
            store.link_peer("ACME", peer)

    plan = run_plans(storage)["close_gaps"]

    done = {}
    for expected in ("recheck.ACME", "collect.ACME", "recheck.BETA", "collect.BETA", "summary"):
        step, = plan.steps({"company": "ACME"}, done)
        assert step.key == expected
        done[step.key] = StepResult("", (), None)


def test_a_verdict_is_refused_with_every_reason_for_a_company_with_nothing():
    judging = run_plans(InMemoryStorage())["verdict"]

    assert judging.default_budget_usd == 5.0
    assert judging.refusals("NONE", {}) == [
        "NONE is not researched; run research first", "NONE has no projection; propose and settle one first"]


def settled_company() -> tuple[InMemoryStorage, InMemoryProjectionStore]:
    storage, projections = InMemoryStorage(), InMemoryProjectionStore()
    with closing(storage.open()) as store:
        store.register_company(Company(ALFA, "0000000002", ALFA, "1231"))
        store.mark_loaded(ALFA, datetime.now(UTC))
    save(projections, projection(cases=("bull", "base", "bear")))
    with projections.writing(ALFA) as writer:
        writer.mark_settled(datetime.now(UTC))
    return storage, projections


def saved_section(key: str, *findings: Finding) -> Section:
    return Section(ALFA, key, key, "It sells shoes.", {}, "has_findings" if findings else "passed", findings,
                   Stamp(date(2026, 5, 31), 2026), None, datetime.now(UTC))


def test_a_settled_projection_does_not_stand_in_for_research():
    storage, projections = settled_company()

    judging = run_plans(storage, projections=projections)["verdict"]

    assert judging.refusals(ALFA, {}) == [f"{ALFA} is not researched; run research first"]


@pytest.mark.parametrize("section, refusals", [
    (saved_section("verdict"), [f"{ALFA} is not researched; run research first"]),
    (saved_section("business", Finding("heading", 1, "a section holds no heading")),
     [f"{ALFA} is not researched; run research first"]),
    (saved_section("business"), []),
])
def test_only_a_passed_item_besides_the_verdict_is_research_for_a_verdict(section, refusals):
    storage, projections = settled_company()
    items = InMemoryResearchStore()
    items.save_section(section)

    assert run_plans(storage, items, projections)["verdict"].refusals(ALFA, {}) == refusals
