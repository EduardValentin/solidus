from solidus.figure_addresses.ports.facade import FigureSource
from solidus.kernel.facade import (
    DERIVED_FIGURES,
    FigureAddress,
    FigurePoint,
    FigureSeries,
    FigureSourceName,
    StoredProjection,
    TreeProjection,
)
from solidus.projections.ports.facade import ProjectionStore
from solidus.projections.usecases.derived_figures import DERIVED_LABELS

PROJECTED = "projected"


class ProjectionFigureSource(FigureSource):
    name: FigureSourceName = "projection"

    def __init__(self, store: ProjectionStore) -> None:
        self._store = store

    def series(self, address: FigureAddress) -> FigureSeries | None:
        return next((series for series in self.addresses(address.company) if series.address == address), None)

    def addresses(self, company: str) -> list[FigureSeries]:
        projection = self._store.stored(company)
        if projection is None:
            return []
        return [series for case, result in projection.results.items() for series in _case_series(projection, case, result)]


def _case_series(projection: StoredProjection, case: str, result: TreeProjection) -> list[FigureSeries]:
    tree = projection.tree
    figures = [(node.name, node.label, node.unit) for node in tree.nodes]
    figures += [(name, DERIVED_LABELS[name], unit) for name, unit in DERIVED_FIGURES.items()]
    return [
        FigureSeries(
            FigureAddress(tree.company, "projection", f"{case}/{name}", "FY"),
            f"{label} ({case} case)",
            unit,
            tuple(FigurePoint(year.fiscal_year, None, None, year.figures.get(name), PROJECTED) for year in result.years),
        )
        for name, label, unit in figures
    ]
