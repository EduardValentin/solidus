from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.kernel.facade import (
    FigureAddress,
    FigurePoint,
    FigureSeries,
    FigureSourceName,
    KpiDefinition,
    WrittenPeriod,
)
from solidus.kpis.ports.facade import KpiStore
from solidus.kpis.usecases.periods import period_ends

READ = "resolved"


class KpiFigureSource(FigureSource):
    name: FigureSourceName = "kpi"

    def __init__(self, store: KpiStore, reader: StoreReader) -> None:
        self._store = store
        self._reader = reader

    def series(self, address: FigureAddress) -> FigureSeries | None:
        definition = self._store.definition(address.company, address.name)
        if definition is None or definition.period_type != address.period_type:
            return None
        return _series(definition, self._points(definition))

    def addresses(self, company: str) -> list[FigureSeries]:
        return [_series(definition, ()) for definition in self._store.definitions(company)]

    def _points(self, definition: KpiDefinition) -> tuple[FigurePoint, ...]:
        ends = period_ends(self._reader, definition.company)
        return tuple(
            FigurePoint(value.fiscal_year, value.fiscal_quarter,
                        ends.get(WrittenPeriod(definition.period_type, value.fiscal_year, value.fiscal_quarter)),
                        value.value, READ)
            for value in self._store.values(definition.company, definition.name)
        )


def _series(definition: KpiDefinition, points: tuple[FigurePoint, ...]) -> FigureSeries:
    address = FigureAddress(definition.company, "kpi", definition.name, definition.period_type)
    return FigureSeries(address, definition.label, definition.unit, points)
