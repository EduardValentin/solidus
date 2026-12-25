from typing import Protocol

from solidus.kernel.facade import ReportData


class ReportRenderer(Protocol):
    def render(self, table: str, data: ReportData) -> str: ...

    def data(self, table: str, data: ReportData) -> dict: ...
