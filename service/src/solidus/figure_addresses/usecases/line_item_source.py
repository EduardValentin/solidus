from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.usecases.figure_series import LabelAndUnit, series_by_address, without_points
from solidus.kernel.facade import (
    FigureAddress,
    FigurePoint,
    FigureSeries,
    FigureSourceName,
    LINE_ITEM_NAMES,
    REGISTRY,
    short_label,
)


class LineItemFigureSource:
    name: FigureSourceName = "line_item"

    def __init__(self, reader: StoreReader) -> None:
        self._reader = reader

    def series(self, address: FigureAddress) -> FigureSeries | None:
        return self._every_series(address.company).get(address)

    def addresses(self, company: str) -> list[FigureSeries]:
        return without_points(self._every_series(company))

    def _every_series(self, company: str) -> dict[FigureAddress, FigureSeries]:
        points = (
            (FigureAddress(company, self.name, row.line_item, row.period_type),
             FigurePoint(row.fiscal_year, row.fiscal_quarter, row.period_end, row.value, row.status))
            for row in self._reader.line_item_values(company)
        )
        return series_by_address(points, _label_and_unit)


def _label_and_unit(address: FigureAddress) -> LabelAndUnit:
    name = address.name
    label = short_label(LINE_ITEM_NAMES[name]) if name in LINE_ITEM_NAMES else name
    unit = REGISTRY[name].unit if name in REGISTRY else ""
    return label, unit
