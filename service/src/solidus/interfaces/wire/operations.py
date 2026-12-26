from typing import Protocol

from solidus.collection.ports.facade import CollectionOperations
from solidus.companies.ports.facade import CompanyOperations
from solidus.explanations.ports.facade import ExplanationOperations
from solidus.figure_addresses.ports.facade import FigureOperations
from solidus.kpis.ports.facade import KpiOperations
from solidus.panels.ports.facade import PanelOperations
from solidus.research_items.ports.facade import DocumentOperations, ResearchOperations
from solidus.runs.ports.facade import RunOperations
from solidus.threads.ports.facade import ThreadOperations
from solidus.quarter_updates.ports.facade import QuarterUpdateOperations
from solidus.projections.ports.facade import ProjectionOperations


class Operations(Protocol):
    @property
    def collection(self) -> CollectionOperations: ...

    @property
    def companies(self) -> CompanyOperations: ...

    @property
    def figures(self) -> FigureOperations: ...

    @property
    def explanations(self) -> ExplanationOperations: ...

    @property
    def panels(self) -> PanelOperations: ...

    @property
    def research(self) -> ResearchOperations: ...

    @property
    def projections(self) -> ProjectionOperations: ...

    @property
    def documents(self) -> DocumentOperations: ...

    @property
    def runs(self) -> RunOperations: ...

    @property
    def kpis(self) -> KpiOperations: ...

    @property
    def threads(self) -> ThreadOperations: ...

    @property
    def quarter_updates(self) -> QuarterUpdateOperations: ...
