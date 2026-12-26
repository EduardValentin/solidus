from collections.abc import Iterator

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.usecases.figure_series import RESOLVED, series_by_address, without_points
from solidus.kernel.facade import (
    FigureAddress,
    FigurePoint,
    FigureSeries,
    FigureSourceName,
    TextFigure,
    written_period,
    WrittenPeriod,
)

AddressedTextFigure = tuple[FigureAddress, WrittenPeriod, TextFigure]


class TextFigureSource:
    name: FigureSourceName = "text_figure"

    def __init__(self, reader: StoreReader) -> None:
        self._reader = reader

    def series(self, address: FigureAddress) -> FigureSeries | None:
        return self._every_series(address.company).get(address)

    def addresses(self, company: str) -> list[FigureSeries]:
        return without_points(self._every_series(company))

    def _every_series(self, company: str) -> dict[FigureAddress, FigureSeries]:
        addressed_figures = sorted(self._addressed_figures(company), key=_latest_last)
        latest_unit_by_address = {address: figure.unit for address, _, figure in addressed_figures}
        ends = {WrittenPeriod(row.period_type, row.fiscal_year, row.fiscal_quarter): row.period_end
                for row in self._reader.line_item_values(company)}
        points = (
            (address, FigurePoint(period.fiscal_year, period.fiscal_quarter, ends.get(period), figure.value, RESOLVED))
            for address, period, figure in addressed_figures
            if figure.unit == latest_unit_by_address[address]
        )
        return series_by_address(points, lambda address: (address.name, latest_unit_by_address[address]))

    def _addressed_figures(self, company: str) -> Iterator[AddressedTextFigure]:
        for figure in self._reader.text_figures(company):
            period = written_period(figure.period)
            if period is None:
                continue
            yield FigureAddress(company, self.name, figure.name, period.period_type), period, figure


def _latest_last(addressed_figure: AddressedTextFigure) -> tuple[int, int]:
    _, period, _ = addressed_figure
    return period.fiscal_year, period.fiscal_quarter or 0
