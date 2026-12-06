from typing import Protocol


class FigureOperations(Protocol):
    def list_figures(self, *, ticker: str) -> list[dict]: ...

    def resolve_figure(self, *, company: str, source: str, name: str, period_type: str) -> dict: ...
