from solidus.companies.ports.facade import CompanySigns, CompanySignSource
from solidus.projections.ports.facade import ProjectionStore


class ProjectionSigns(CompanySignSource):
    def __init__(self, store: ProjectionStore) -> None:
        self._store = store

    def signs(self, company: str) -> CompanySigns:
        projection = self._store.stored(company)
        settled = projection is not None and projection.settled_at is not None
        return CompanySigns("projected" if settled else None, ())
