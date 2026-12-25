from collections.abc import Callable, Collection, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial

from solidus.agent_runtimes.claude_sdk.facade import ClaudeAgentRunner, ClaudeCodeRuntime, RunnerSettings
from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.app import config
from solidus.app.diagnostics import LoggingDiagnostics
from solidus.reports.tables.facade import TableRenderer
from solidus.sources.price.facade import YahooPriceSource
from solidus.sources.sec.fetch.facade import HttpSecSource, RawCache, SecHttp
from solidus.sources.sec.parse.facade import SecParser
from solidus.sources.web.facade import HttpWebSource
from solidus.storage.files.facade import DiskWorkspaceFiles
from solidus.storage.postgres.facade import (
    connect,
    migrate,
    PooledConnections,
    PostgresJobQueue,
    PostgresKpiStore,
    PostgresPanelStore,
    PostgresProjectionStore,
    PostgresResearchStore,
    PostgresRunStore,
    PostgresStorage,
    PostgresThreadStore,
)
from solidus.collection.usecases.facade import (
    company_document,
    ContextOperations,
    load_company,
    ServiceContext,
    table_data_of,
)
from solidus.collection.ports.facade import CollectionOperations, Storage, Store, StoreReader
from solidus.companies.ports.facade import CompanyOperations
from solidus.companies.usecases.facade import company_gaps, CompanyPorts, CompanyService
from solidus.explanations.ports.facade import ExplanationOperations
from solidus.explanations.usecases.facade import ExplanationService, KpiMeanings
from solidus.figure_addresses.ports.facade import FigureOperations, FigureSource
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.interfaces.wire.facade import tool_names
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import COLLECTION_KINDS
from solidus.kpis.ports.facade import KpiOperations, KpiStore
from solidus.kpis.usecases.facade import (
    KpiFigureSource,
    KpiPorts,
    KpiService,
    KpiSignSource,
    last_value_before,
    waiting,
)
from solidus.panels.ports.facade import PanelOperations
from solidus.panels.usecases.facade import PanelService, seed_standard_panels
from solidus.projections.ports.facade import ProjectionOperations, ProjectionStore
from solidus.projections.usecases.facade import ProjectionFigureSource, ProjectionService, ProjectionSigns
from solidus.research_items.ports.facade import DocumentOperations, ResearchOperations
from solidus.research_items.usecases.facade import (
    ResearchPorts,
    ResearchService,
    ResearchSignSource,
    SavedDocumentService,
)
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import CloseGapsPlan, ReadKpisPlan, SingleAgentPlan, WaitingKpi
from solidus.run_plans.ports.facade import RunPlan
from solidus.runs.ports.facade import RunOperations, RunScopeOperations, RunStore
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService
from solidus.threads.ports.facade import ThreadOperations, ThreadStore
from solidus.threads.usecases.facade import company_header, ThreadPorts, ThreadService


ASSISTANT = "company-assistant"
REPLY_BUDGET_USD = 1
RESEARCH_PAGE = 100
PANEL_PAGE = 100
MOST_ACTIVE_RUNS = 100


def build_context() -> ServiceContext:
    user_agent = config.sec_user_agent()
    storage = PostgresStorage(PooledConnections(config.database_url()))
    return ServiceContext(
        sec=HttpSecSource(SecHttp(user_agent, RawCache(config.sec_cache_dir()))),
        prices=YahooPriceSource(),
        web=HttpWebSource(),
        files=DiskWorkspaceFiles(config.documents_dir()),
        storage=storage,
        raw_tables=storage,
        years=config.years_of_history(),
        now=lambda: datetime.now(UTC),
        parser=SecParser(),
        renderer=TableRenderer(),
        diagnostics=LoggingDiagnostics(),
    )


@dataclass(frozen=True)
class ServiceOperations:
    collection: CollectionOperations
    companies: CompanyOperations
    figures: FigureOperations
    explanations: ExplanationOperations
    panels: PanelOperations
    research: ResearchOperations
    projections: ProjectionOperations
    documents: DocumentOperations
    runs: RunOperations
    kpis: KpiOperations
    threads: ThreadOperations


def build_operations() -> ServiceOperations:
    context = build_context()
    # Its own pool: the KPI figure source reads it while a reading connection is held
    kpis = PostgresKpiStore(PooledConnections(config.database_url()))
    reported_sources_of = partial(reported_figure_sources, kpis)
    projections = PostgresProjectionStore(PooledConnections(config.database_url()))
    sources_of = partial(figure_sources, kpis, projections)
    panels = build_panel_service(context, sources_of)
    research = ResearchPorts(PostgresResearchStore(PooledConnections(config.database_url())), context.storage,
                             reported_sources_of, context.now, partial(page_panel_ids, panels))
    kpi_ports = KpiPorts(kpis, context.storage, partial(company_document, context))
    companies = CompanyService(CompanyPorts(
        sec=context.sec, parser=context.parser, storage=context.storage, jobs=build_job_queue(),
        signs=(ResearchSignSource(research), ProjectionSigns(projections), KpiSignSource(kpis, context.storage)),
        now=context.now))
    research_service = ResearchService(research)
    run_store = build_run_store()
    runs = build_run_service(kpi_ports, run_store)
    return ServiceOperations(
        ContextOperations(context),
        companies,
        FigureService(context.storage, sources_of),
        ExplanationService(context.storage, sources_of, (KpiMeanings(kpis.definition),)),
        panels,
        research_service,
        build_projection_service(projections, reported_sources_of, context.now),
        SavedDocumentService(context.storage, context.files),
        runs,
        KpiService(kpi_ports),
        build_thread_service(PostgresThreadStore(PooledConnections(config.database_url())), context.storage, companies,
                             research_service, run_store, runs),
    )


def build_thread_service(
    store: ThreadStore, storage: Storage, companies: CompanyOperations, research: ResearchOperations,
    run_store: RunStore, runs: RunOperations,
) -> ThreadService:
    def start_reply(company: str, text: str) -> dict:
        return runs.start_run(kind=SingleAgentPlan.kind, company=company,
                              request={"agent": ASSISTANT, "input": text}, budget_usd=REPLY_BUDGET_USD)

    def is_loaded(company: str) -> bool:
        with closing(storage.open_read_only()) as reader, reader.transaction():
            known = reader.known_company(company)
        return known is not None and known.loaded_at is not None

    return ThreadService(ThreadPorts(
        store=store,
        start_reply=start_reply,
        run_of=lambda run_id: runs.run(run_id=run_id),
        runs_started_by=partial(started_runs, run_store, runs),
        active_runs=partial(active_runs, run_store),
        company_header=partial(reply_header, companies, research),
        is_loaded=is_loaded,
    ))


def reply_header(companies: CompanyOperations, research: ResearchOperations, company: str) -> str | None:
    # list_companies and not open_company, which queues a refresh of old data
    entry = next((each for each in companies.list_companies() if each["ticker"] == company), None)
    if entry is None or entry["loaded_at"] is None:
        return None
    items: list[dict] = []
    more = True
    while more:
        page = research.read_research(company=company, include_text=False, limit=RESEARCH_PAGE, offset=len(items))
        items += page["items"]
        more = page["more"] > 0
    return company_header(entry, items)


def started_runs(store: RunStore, runs: RunOperations, run_id: int) -> list[dict]:
    return [{"run_id": run.id, "kind": run.kind, "status_label": runs.run(run_id=run.id)["status_label"]}
            for run in store.started_by(run_id)]


def active_runs(store: RunStore, company: str) -> set[int]:
    runs, _ = store.list(company, SingleAgentPlan.kind, True, MOST_ACTIVE_RUNS, 0)
    return {run.id for run in runs}


def page_panel_ids(panels: PanelOperations, company: str) -> Collection[int]:
    ids: list[int] = []
    shown = 0
    while True:
        page = panels.company_layout(ticker=company, limit=PANEL_PAGE, offset=shown)
        ids += [panel["id"] for panel in page["panels"]]
        shown += len(page["panels"])
        if not page["more"]:
            return {*ids, *(panel["id"] for panel in page["hidden"])}


def build_run_service(kpis: KpiPorts, store: RunStore) -> RunService:
    plans = build_run_plans(build_definitions(), kpis.storage, kpis)
    return RunService(RunPorts(store, kpis.storage, build_job_queue(), tuple(plans.values()),
                               config.run_budget_usd(), config.agent_auth()))


def build_run_plans(definitions: DefinitionFiles, storage: Storage, kpis: KpiPorts) -> dict[str, RunPlan]:
    """Every kind of run by its name. The service starts these kinds and the worker's engine works them."""
    plans = (
        SingleAgentPlan(definitions),
        CloseGapsPlan(partial(gaps_of, storage), partial(loaded_peers_of, storage)),
        ReadKpisPlan(partial(read_kpis_text, kpis), partial(waiting_kpis, kpis)),
    )
    return {plan.kind: plan for plan in plans}


def gaps_of(storage: Storage, ticker: str) -> dict:
    with closing(storage.open_read_only()) as reader:
        return company_gaps(reader, ticker, reader.line_item_values(ticker))


def loaded_peers_of(storage: Storage, company: str) -> list[str]:
    # A peer that is not loaded yet has nothing to close, though every breakdown of it reads as missing
    with closing(storage.open_read_only()) as reader:
        return [peer for peer in reader.peers(company) if reader.known_company(peer).loaded_at is not None]


def read_kpis_text(kpis: KpiPorts, company: str) -> str:
    outcome = KpiService(kpis).read_kpis_by_rule(company=company)
    lines = [
        *(f"{kpi['name']}, {kpi['period']}: read {kpi['value']:.15g} from {kpi['document']}" for kpi in outcome["read"]),
        *(f"{kpi['name']}, {kpi['period']}: left, {kpi['reason']}" for kpi in outcome["not_read"]),
    ]
    return "\n".join(lines) or "No KPI is waiting to be read."


def waiting_kpis(kpis: KpiPorts, company: str) -> list[WaitingKpi]:
    with closing(kpis.storage.open_read_only()) as reader:
        unread = waiting(kpis.store, reader, company)
    values = kpis.store.values(company)
    return [(definition, period, last_value_before(values, definition, period)) for definition, period in unread]


def build_run_store() -> PostgresRunStore:
    return PostgresRunStore(PooledConnections(config.database_url()))


def build_definitions() -> DefinitionFiles:
    return DefinitionFiles(config.agents_dir(), tool_names())


def build_run_engine(context: ServiceContext) -> RunEngine:
    state = config.agent_state_dir()
    settings = RunnerSettings(config.agent_models(), tool_names(), config.tools_url(), config.run_id_header(), state)
    runner = ClaudeAgentRunner(ClaudeCodeRuntime(state), settings)
    definitions = build_definitions()
    kpis = KpiPorts(PostgresKpiStore(PooledConnections(config.database_url())), context.storage,
                    partial(company_document, context))
    plans = build_run_plans(definitions, context.storage, kpis)
    ports = EnginePorts(build_run_store(), runner, definitions, config.parallel_steps())
    return RunEngine(ports, plans)


def reported_figure_sources(kpis: KpiStore, reader: StoreReader) -> tuple[FigureSource, ...]:
    return *store_figure_sources(reader), KpiFigureSource(kpis, reader)


def figure_sources(kpis: KpiStore, projections: ProjectionStore, reader: StoreReader) -> tuple[FigureSource, ...]:
    return *reported_figure_sources(kpis, reader), ProjectionFigureSource(projections)


def build_panel_service(
    context: ServiceContext, sources_of: Callable[[StoreReader], Sequence[FigureSource]],
) -> PanelService:
    # A panel's data holds a reading connection while it takes others, so one shared pool could run dry
    return PanelService(
        PostgresPanelStore(PooledConnections(config.database_url())),
        PostgresStorage(PooledConnections(config.database_url())),
        sources_of,
        partial(table_data_of, context),
    )


def build_projection_service(
    store: ProjectionStore, sources_of: Callable[[StoreReader], Sequence[FigureSource]], now: Callable[[], datetime],
) -> ProjectionService:
    # Its own pool: a writer holds the lock's connection while it reads figures, so sharing one could run dry.
    storage = PostgresStorage(PooledConnections(config.database_url()))
    return ProjectionService(store, storage, FigureService(storage, sources_of), now)


def build_run_scope() -> RunScopeOperations:
    return RunScope(build_run_store(),
                    PostgresStorage(PooledConnections(config.database_url())))


def build_job_queue() -> PostgresJobQueue:
    return PostgresJobQueue(PooledConnections(config.database_url()))


def build_worker_lanes() -> list[JobRunner]:
    context = build_context()
    queue = build_job_queue()
    load = partial(load_company, context)
    engine = build_run_engine(context)
    # Two lanes, so that a step of a run can queue a load and wait for it. Only the first lane recovers
    return [
        JobRunner(queue, COLLECTION_KINDS, {kind: load for kind in COLLECTION_KINDS}, engine.fail_interrupted),
        JobRunner(queue, ("agent_run",), {"agent_run": engine.execute}),
    ]


@contextmanager
def open_store() -> Iterator[Store]:
    connections = PooledConnections(config.database_url())
    try:
        with closing(PostgresStorage(connections).open()) as store:
            yield store
    finally:
        connections.close()


def migrate_database() -> list[str]:
    with connect(config.database_url()) as connection:
        applied = migrate(connection)
    with closing(PooledConnections(config.database_url())) as connections:
        seed_standard_panels(PostgresPanelStore(connections))
    return applied
