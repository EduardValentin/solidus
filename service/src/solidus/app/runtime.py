from collections.abc import Callable, Collection, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
import time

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
    prepare_gap_documents,
    ServiceContext,
    table_data_of,
    tables_data_of,
)
from solidus.collection.ports.facade import CollectionOperations, Storage, Store, StoreReader
from solidus.companies.ports.facade import CompanyOperations, NotFound
from solidus.companies.usecases.facade import (
    await_peer_loads,
    company_depth,
    company_gaps,
    proposal_refusal,
    CompanyPorts,
    CompanyService,
    link_peers,
    refresh_and_wait,
)
from solidus.explanations.ports.facade import ExplanationOperations
from solidus.explanations.usecases.facade import ExplanationService, KpiMeanings
from solidus.figure_addresses.ports.facade import FigureOperations, FigureSource
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.interfaces.wire.facade import tool_names
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import COLLECTION_KINDS, InvalidTicker, ticker_symbol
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
from solidus.projections.usecases.facade import (
    projection_brief,
    proposal_problems,
    ProjectionFigureSource,
    ProjectionService,
    ProjectionSigns,
    ProjectionVerdictInputs,
)
from solidus.research_items.ports.facade import DocumentOperations, ResearchOperations
from solidus.research_items.usecases.facade import (
    findings_of,
    has_passed_research,
    ResearchPorts,
    ResearchService,
    ResearchSignSource,
    supporting_figures,
    SavedDocumentService,
    reported_quarters,
    target_refusals,
    VERDICT_KEY,
    withhold_sections,
    close_sections,
    note_open_points,
)
from solidus.quarter_updates.ports.facade import QuarterUpdateOperations
from solidus.quarter_updates.usecases.facade import QuarterPorts, QuarterUpdateService, Selectable, selectable
from solidus.run_plans.engine.facade import EnginePorts, RunEngine
from solidus.run_plans.plans.facade import (
    CloseGapsPlan,
    JudgmentPlan,
    ProposeProjectionPlan,
    QuarterUpdatePlan,
    QuarterWork,
    ReadKpisPlan,
    ResearchPlan,
    ResearchWork,
    SingleAgentPlan,
    VerdictPlan,
    WaitingKpi,
)
from solidus.run_plans.ports.facade import RunPlan
from solidus.runs.ports.facade import RunOperations, RunScopeOperations, RunStore
from solidus.runs.usecases.facade import RunPorts, RunScope, RunService
from solidus.threads.ports.facade import QuestionScope, ThreadOperations, ThreadRefused, ThreadStore
from solidus.threads.usecases.facade import company_header, Resume, ThreadPorts, ThreadService


REPLY_BUDGET_USD = 1
RESEARCH_PAGE = 100
PANEL_PAGE = 100
MOST_ACTIVE_RUNS = 100
LATEST_QUARTERS = 8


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
    quarter_updates: QuarterUpdateOperations


class ResearchProseCheck:
    def __init__(self, research: ResearchPorts) -> None:
        self._research = research

    def findings(self, company: str, texts: Sequence[str]) -> list[list[str]]:
        supporting = supporting_figures(self._research, company)
        # The text's own length as the word limit: the projection counts its words itself.
        return [[finding.text for finding in findings_of(text, len(text), supporting, company)] for text in texts]


@dataclass(frozen=True)
class DomainPorts:
    """What the operations of the API and the plans of the worker's runs are both built on."""

    kpis: KpiPorts
    projections: ProjectionStore
    reported_sources_of: Callable[[StoreReader], Sequence[FigureSource]]
    sources_of: Callable[[StoreReader], Sequence[FigureSource]]
    panels: PanelService
    research: ResearchPorts
    companies: CompanyPorts


def build_domain_ports(context: ServiceContext) -> DomainPorts:
    # Its own pool: the KPI figure source reads it while a reading connection is held
    kpis = PostgresKpiStore(PooledConnections(config.database_url()))
    reported_sources_of = partial(reported_figure_sources, kpis)
    projections = PostgresProjectionStore(PooledConnections(config.database_url()))
    sources_of = partial(figure_sources, kpis, projections)
    panels = build_panel_service(context, sources_of)
    research = ResearchPorts(PostgresResearchStore(PooledConnections(config.database_url())), context.storage,
                             reported_sources_of, context.now, partial(page_panel_ids, panels),
                             ProjectionVerdictInputs(projections))
    kpi_ports = KpiPorts(kpis, context.storage, partial(company_document, context))
    companies = CompanyPorts(
        sec=context.sec, parser=context.parser, storage=context.storage, jobs=build_job_queue(),
        signs=(ResearchSignSource(research), ProjectionSigns(projections), KpiSignSource(kpis, context.storage)),
        now=context.now)
    return DomainPorts(kpi_ports, projections, reported_sources_of, sources_of, panels, research, companies)


def build_operations() -> ServiceOperations:
    context = build_context()
    ports = build_domain_ports(context)
    companies = CompanyService(ports.companies)
    research = ResearchService(ports.research)
    run_store = build_run_store()
    runs = build_run_service(ports, run_store, context)
    return ServiceOperations(
        ContextOperations(context),
        companies,
        FigureService(context.storage, ports.sources_of),
        ExplanationService(context.storage, ports.sources_of, (KpiMeanings(ports.kpis.store.definition),)),
        ports.panels,
        research,
        build_projection_service(ports.projections, ports.reported_sources_of, context.now, ports.research),
        SavedDocumentService(context.storage, context.files, context.sec, context.parser, context.web),
        runs,
        KpiService(ports.kpis),
        build_thread_service(PostgresThreadStore(PooledConnections(config.database_url())), context.storage, companies,
                             research, run_store, runs, ports.projections),
        QuarterUpdateService(quarter_ports(ports.research, ports.companies, ports.kpis)),
    )


def quarter_ports(research: ResearchPorts, companies: CompanyPorts, kpis: KpiPorts) -> QuarterPorts:
    return QuarterPorts(
        research=partial(loaded_research, research.storage, ResearchService(research)),
        depth=partial(company_depth, companies),
        latest_quarter=partial(latest_quarter, research),
        kpis_waiting=partial(waiting_kpi_labels, kpis),
        budget_usd=min(QuarterUpdatePlan.default_budget_usd, config.run_budget_usd()),
    )


def quarter_selection(ports: QuarterPorts, company: str) -> Selectable | None:
    # start_run already gives the reason for a company that is invalid or not loaded
    try:
        company = ticker_symbol(company)
    except InvalidTicker:
        return None
    research = ports.research(company)
    if research is None:
        return None
    return selectable(research, ports.depth(company), ports.latest_quarter(company))


def loaded_research(storage: Storage, research: ResearchOperations, company: str) -> dict | None:
    return whole_research(research, company) if is_loaded(storage, company) else None


def whole_research(research: ResearchOperations, company: str) -> dict:
    """Every page of read_research joined, without the texts."""
    items: list[dict] = []
    more = True
    while more:
        page = research.read_research(company=company, include_text=False, limit=RESEARCH_PAGE, offset=len(items))
        items += page["items"]
        more = page["more"] > 0
    return {"company": company, "latest": page["latest"], "items": items}


def latest_quarter(research: ResearchPorts, company: str) -> str | None:
    return next(iter(reported_quarters(research, company)), None)


def waiting_kpi_labels(kpis: KpiPorts, company: str) -> list[tuple[str, str]]:
    return [(definition.name, definition.label) for definition, _, _ in waiting_kpis(kpis, company)]


def build_thread_service(
    store: ThreadStore, storage: Storage, companies: CompanyOperations, research: ResearchOperations,
    run_store: RunStore, runs: RunOperations, projections: ProjectionStore,
) -> ThreadService:
    def start_reply(company: str, text: str, scope: QuestionScope, resume: Resume | None) -> dict:
        prefix = ""
        agent = "company-assistant"
        if scope == "projection":
            projection = projections.stored(company)
            if projection is None:
                raise ThreadRefused([f"{company} has no stored projection. Propose one first."])
            agent = "projection-assistant"
            with closing(storage.open_read_only()) as reader, reader.transaction():
                rows = reader.line_item_values(company, projection.tree.base_fiscal_year)
            prefix = f"{projection_brief(projection, rows)}\n"
        request = {"agent": agent, "input": prefix + text}
        if resume:
            request.update(conversation=resume.conversation, resume_input=prefix + resume.input)
        return runs.start_run(kind=SingleAgentPlan.kind, company=company, request=request, budget_usd=REPLY_BUDGET_USD)

    return ThreadService(ThreadPorts(
        store=store,
        start_reply=start_reply,
        run_of=lambda run_id: runs.run(run_id=run_id),
        runs_started_by=partial(started_runs, run_store, runs),
        active_runs=partial(active_runs, run_store),
        company_header=partial(reply_header, companies, research),
        is_loaded=partial(is_loaded, storage),
    ))


def is_loaded(storage: Storage, company: str) -> bool:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        known = reader.known_company(company)
    return known is not None and known.loaded_at is not None


def reply_header(companies: CompanyOperations, research: ResearchOperations, company: str) -> str | None:
    # list_companies and not open_company, which queues a refresh of old data
    entry = next((each for each in companies.list_companies() if each["ticker"] == company), None)
    if entry is None or entry["loaded_at"] is None:
        return None
    return company_header(entry, whole_research(research, company)["items"])


def started_runs(store: RunStore, runs: RunOperations, run_id: int) -> list[dict]:
    return [{"run_id": run.id, "kind": run.kind, "status_label": runs.run(run_id=run.id)["status_label"]}
            for run in store.started_by(run_id)]


def active_runs(store: RunStore, company: str) -> set[int]:
    runs, _ = store.list(company, SingleAgentPlan.kind, True, MOST_ACTIVE_RUNS, 0)
    return {run.id for run in runs}


def whole_page(panels: PanelOperations, company: str) -> tuple[list[dict], list[dict]]:
    """Every shown panel of a company's page, then the hidden ones."""
    shown: list[dict] = []
    while True:
        page = panels.company_layout(ticker=company, limit=PANEL_PAGE, offset=len(shown))
        shown += page["panels"]
        if not page["more"]:
            return shown, page["hidden"]


def page_panel_ids(panels: PanelOperations, company: str) -> Collection[int]:
    shown, hidden = whole_page(panels, company)
    return {panel["id"] for panel in [*shown, *hidden]}


def shown_panels(panels: PanelOperations, company: str) -> list[tuple[int, str]]:
    shown, _ = whole_page(panels, company)
    return [(panel["id"], panel["title"] or panel["key"]) for panel in shown]


def build_run_service(ports: DomainPorts, store: RunStore, context: ServiceContext) -> RunService:
    plans = build_run_plans(build_definitions(), ports.kpis.storage, ports.kpis, ports.research, ports.companies,
                            ports.panels, ports.projections, partial(recheck_statements, context))
    return RunService(RunPorts(store, ports.kpis.storage, build_job_queue(), tuple(plans.values()),
                               config.run_budget_usd(), config.agent_auth()))


def build_run_plans(
    definitions: DefinitionFiles, storage: Storage, kpis: KpiPorts, research: ResearchPorts, companies: CompanyPorts,
    panels: PanelOperations, projections: ProjectionStore, recheck: Callable[[str], str],
) -> dict[str, RunPlan]:
    """Every kind of run by its name. The service starts these kinds and the worker's engine works them."""
    close_gaps = CloseGapsPlan(partial(gaps_of, storage), partial(loaded_peers_of, storage), recheck)
    plans = (
        SingleAgentPlan(definitions),
        close_gaps,
        ReadKpisPlan(partial(read_kpis_text, kpis), partial(waiting_kpis, kpis)),
        ResearchPlan(research_work(research, companies, panels), close_gaps),
        JudgmentPlan(partial(judgment_target_refusals, research)),
        ProposeProjectionPlan(partial(proposal_problems, projections), partial(proposal_refusal_of, companies),
                              partial(projection_changed_at, projections)),
        VerdictPlan(partial(has_passed_research, research), research.verdict_inputs.inputs,
                    partial(verdict_saved_at, research),
                    partial(note_open_points, research, keys=(VERDICT_KEY,))),
        QuarterUpdatePlan(quarter_work(research, companies, kpis, panels)),
    )
    return {plan.kind: plan for plan in plans}


def proposal_refusal_of(companies: CompanyPorts, company: str) -> str | None:
    return proposal_refusal(company, company_depth(companies, company))


def projection_changed_at(projections: ProjectionStore, company: str) -> datetime | None:
    held = projections.stored(company)
    return None if held is None else held.changed_at


def verdict_saved_at(research: ResearchPorts, company: str) -> datetime | None:
    return next((section.saved_at for section in research.research.sections(company) if section.key == VERDICT_KEY),
                None)


def research_work(research: ResearchPorts, companies: CompanyPorts, panels: PanelOperations) -> ResearchWork:
    return ResearchWork(
        link_peers=partial(link_peers, companies),
        await_peer_loads=partial(await_peer_loads, companies, wait=time.sleep),
        peers_of=partial(peers_of, companies.storage),
        latest_quarters=partial(latest_quarters, research),
        panels=partial(shown_panels, panels),
        withhold=partial(withhold_named, research),
        close=partial(close_named, research),
        states=partial(section_states, research),
    )


def quarter_work(
    research: ResearchPorts, companies: CompanyPorts, kpis: KpiPorts, panels: PanelOperations,
) -> QuarterWork:
    return QuarterWork(
        selectable=partial(quarter_selection, quarter_ports(research, companies, kpis)),
        refresh=partial(refresh_and_wait, companies, wait=time.sleep),
        read_kpis_by_rule=partial(read_kpis_text, kpis),
        kpis_waiting=partial(waiting_kpis, kpis),
        withhold=partial(withhold_named, research),
        close=partial(close_named, research),
        states=partial(section_states, research),
        panels=partial(shown_panels, panels),
    )


def peers_of(storage: Storage, company: str) -> list[str]:
    with closing(storage.open_read_only()) as reader:
        return reader.peers(company)


def latest_quarters(research: ResearchPorts, company: str) -> Sequence[str]:
    return reported_quarters(research, company)[:LATEST_QUARTERS]


def section_states(research: ResearchPorts, company: str) -> dict[str, str]:
    return {section.key: section.status for section in research.research.sections(company)}


def withhold_named(research: ResearchPorts, company: str, keys: Sequence[str], findings: Sequence[str],
                   already_cut: bool = False) -> str:
    return ", ".join(withhold_sections(research, company, keys, findings, already_cut))


def close_named(research: ResearchPorts, company: str, keys: Sequence[str], findings: Sequence[str],
                points: Sequence[str], broken: Sequence[str] = ()) -> str:
    return ", ".join(close_sections(research, company, keys, findings, points, broken))


def judgment_target_refusals(research: ResearchPorts, company: str, target: str) -> list[str]:
    # start_run already gives the reason for a company that is invalid or not loaded
    try:
        if not is_loaded(research.storage, ticker_symbol(company)):
            return []
        return target_refusals(research, company, target)
    except (InvalidTicker, NotFound):
        return []


def gaps_of(storage: Storage, ticker: str) -> dict:
    with closing(storage.open_read_only()) as reader:
        return company_gaps(reader, ticker, reader.line_item_values(ticker))


def line_item_gaps(reader: StoreReader, ticker: str) -> list[dict]:
    return company_gaps(reader, ticker, reader.line_item_values(ticker))["line_items"]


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


def recheck_statements(context: ServiceContext, ticker: str) -> str:
    receipt = ContextOperations(context).collect_company(ticker=ticker)
    if receipt["status"] == "failed":
        raise RuntimeError(receipt["reason"])
    prepare_gap_documents(context, ticker)
    return receipt["status"]


def build_run_engine(context: ServiceContext) -> RunEngine:
    state = config.agent_state_dir()
    settings = RunnerSettings(config.agent_models(), tool_names(), config.tools_url(), config.run_id_header(), state)
    runner = ClaudeAgentRunner(ClaudeCodeRuntime(state), settings)
    definitions = build_definitions()
    domain = build_domain_ports(context)
    plans = build_run_plans(definitions, context.storage, domain.kpis, domain.research, domain.companies,
                            domain.panels, domain.projections, partial(recheck_statements, context))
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
        partial(tables_data_of, context),
        line_item_gaps,
    )


def build_projection_service(
    store: ProjectionStore, sources_of: Callable[[StoreReader], Sequence[FigureSource]], now: Callable[[], datetime],
    research: ResearchPorts,
) -> ProjectionService:
    # Its own pool: a writer holds the lock's connection while it reads figures, so sharing one could run dry.
    storage = PostgresStorage(PooledConnections(config.database_url()))
    return ProjectionService(store, storage, FigureService(storage, sources_of), now, ResearchProseCheck(research))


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
