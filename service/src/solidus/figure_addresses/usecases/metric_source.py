from datetime import date

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.usecases.figure_series import (
    COMPUTED,
    LabelAndUnit,
    series_by_address,
    status_of,
    without_points,
)
from solidus.kernel.facade import (
    FigureAddress,
    FigurePoint,
    FigureSeries,
    FigureSourceName,
    METRIC_NAMES,
    METRIC_UNITS,
    short_label,
)

PeriodKey = tuple[str, int, int | None]


class MetricFigureSource:
    name: FigureSourceName = "metric"

    def __init__(self, reader: StoreReader) -> None:
        self._reader = reader

    def series(self, address: FigureAddress) -> FigureSeries | None:
        return self._every_series(address.company).get(address)

    def addresses(self, company: str) -> list[FigureSeries]:
        return without_points(self._every_series(company))

    def _every_series(self, company: str) -> dict[FigureAddress, FigureSeries]:
        period_ends = self._period_ends(company)
        points = (
            (FigureAddress(company, self.name, row.metric, row.period_type),
             FigurePoint(row.fiscal_year, row.fiscal_quarter,
                         period_ends.get((row.period_type, row.fiscal_year, row.fiscal_quarter)),
                         row.value, status_of(row.value, COMPUTED)))
            for row in self._reader.metrics(company)
        )
        return series_by_address(points, _label_and_unit)

    def _period_ends(self, company: str) -> dict[PeriodKey, date]:
        return {(row.period_type, row.fiscal_year, row.fiscal_quarter): row.period_end
                for row in self._reader.line_item_values(company)}


def _label_and_unit(address: FigureAddress) -> LabelAndUnit:
    name = address.name
    label = short_label(METRIC_NAMES[name]) if name in METRIC_NAMES else name
    return label, METRIC_UNITS.get(name, "")
