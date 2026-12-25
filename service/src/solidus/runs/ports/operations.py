from collections.abc import Mapping
from typing import Protocol


class RunKind(Protocol):
    kind: str
    default_budget_usd: float

    def refusals(self, company: str, request: Mapping[str, object]) -> list[str]: ...


class RunOperations(Protocol):
    def start_run(self, *, kind: str, company: str, request: dict, budget_usd: float | None) -> dict: ...

    def run(self, *, run_id: int) -> dict: ...

    def list_runs(self, *, company: str | None, kind: str | None, active: bool, limit: int, offset: int) -> dict: ...

    def list_run_kinds(self) -> dict: ...

    def run_events(self, *, run_id: int, after: int, limit: int) -> dict: ...

    def cancel_run(self, *, run_id: int) -> dict: ...


class RunScopeOperations(Protocol):
    def allow_write(self, *, run_id: int, step: str, company: str) -> None: ...
