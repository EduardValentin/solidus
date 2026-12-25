from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial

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
    PostgresPanelStore,
    PostgresProjectionStore,
    PostgresResearchStore,
    PostgresRunStore,
    PostgresStorage,
)
from solidus.collection.usecases.facade import ContextOperations, load_company, ServiceContext, table_data_of
from solidus.collection.ports.facade import CollectionOperations, Store, StoreReader
from solidus.companies.ports.facade import CompanyOperations
from solidus.companies.usecases.facade import CompanyPorts, CompanyService
from solidus.explanations.ports.facade import ExplanationOperations
from solidus.explanations.usecases.facade import ExplanationService
from solidus.figure_addresses.ports.facade import FigureOperations, FigureSource
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.jobs.usecases.facade import JobRunner
from solidus.kernel.facade import COLLECTION_KINDS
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
from solidus.runs.ports.facade import RunScopeOperations
from solidus.runs.usecases.facade import RunScope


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


def build_operations() -> ServiceOperations:
    context = build_context()
    research = ResearchPorts(PostgresResearchStore(PooledConnections(config.database_url())), context.storage,
                             store_figure_sources, context.now)
    projections = PostgresProjectionStore(PooledConnections(config.database_url()))
    sources_of = partial(figure_sources, projections)
    return ServiceOperations(
        ContextOperations(context),
        CompanyService(CompanyPorts(sec=context.sec, parser=context.parser, storage=context.storage,
                                    jobs=build_job_queue(),
                                    signs=(ResearchSignSource(research), ProjectionSigns(projections)),
                                    now=context.now)),
        FigureService(context.storage, sources_of),
        ExplanationService(context.storage, sources_of, ()),
        build_panel_service(context, sources_of),
        ResearchService(research),
        build_projection_service(projections, context.now),
        SavedDocumentService(context.storage, context.files),
    )


def figure_sources(projections: ProjectionStore, reader: StoreReader) -> tuple[FigureSource, ...]:
    return *store_figure_sources(reader), ProjectionFigureSource(projections)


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


def build_projection_service(store: ProjectionStore, now: Callable[[], datetime]) -> ProjectionService:
    # Its own pool: a writer holds the lock's connection while it reads figures, so sharing one could run dry.
    storage = PostgresStorage(PooledConnections(config.database_url()))
    return ProjectionService(store, storage, FigureService(storage, store_figure_sources), now)


def build_run_scope() -> RunScopeOperations:
    return RunScope(PostgresRunStore(PooledConnections(config.database_url())),
                    PostgresStorage(PooledConnections(config.database_url())))


def build_job_queue() -> PostgresJobQueue:
    return PostgresJobQueue(PooledConnections(config.database_url()))


def build_worker_lanes() -> list[JobRunner]:
    context = build_context()
    queue = build_job_queue()
    load = partial(load_company, context)
    return [
        JobRunner(queue, COLLECTION_KINDS, {kind: load for kind in COLLECTION_KINDS}),
        JobRunner(queue, ("agent_run",), {}),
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
