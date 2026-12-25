from typing import Protocol

DEFAULT_ENTRIES = 50


class ExplanationOperations(Protocol):
    def explain_figure(self, *, ticker: str, source: str, name: str, period_type: str) -> dict: ...

    def list_explanations(self, *, kind: str, limit: int, offset: int) -> dict: ...
