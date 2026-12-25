from typing import Protocol

from solidus.kernel.facade import FigureAddress, FigureSeries


class ReportedFigures(Protocol):
    def series(self, address: FigureAddress) -> FigureSeries | None: ...
