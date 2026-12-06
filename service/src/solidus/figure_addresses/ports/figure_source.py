from typing import Protocol

from solidus.kernel.facade import FigureAddress, FigureSeries, FigureSourceName


class FigureSource(Protocol):
    name: FigureSourceName

    def series(self, address: FigureAddress) -> FigureSeries | None: ...

    def addresses(self, company: str) -> list[FigureSeries]: ...
