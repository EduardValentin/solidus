from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.usecases.figure_series import (
    LabelAndUnit,
    RESOLVED,
    series_by_address,
    status_of,
    without_points,
)
from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries, FigureSourceName

_MEMBER_SEPARATOR = "/"


class BreakdownFigureSource:
    name: FigureSourceName = "breakdown"

    def __init__(self, reader: StoreReader) -> None:
        self._reader = reader

    def series(self, address: FigureAddress) -> FigureSeries | None:
        return self._every_series(address.company).get(address)

    def addresses(self, company: str) -> list[FigureSeries]:
        return without_points(self._every_series(company))

    def _every_series(self, company: str) -> dict[FigureAddress, FigureSeries]:
        points = (
            (FigureAddress(company, self.name, f"{row.breakdown}{_MEMBER_SEPARATOR}{row.member}", "FY"),
             FigurePoint(row.fiscal_year, None, row.period_end, row.value, status_of(row.value, RESOLVED)))
            for row in self._reader.breakdown_figures(company)
        )
        return series_by_address(points, _label_and_unit)


def _label_and_unit(address: FigureAddress) -> LabelAndUnit:
    _, _, member = address.name.partition(_MEMBER_SEPARATOR)
    return member, "USD"
