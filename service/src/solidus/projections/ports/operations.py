from typing import Protocol

DEFAULT_PROJECTIONS = 50


class ProjectionOperations(Protocol):
    def save_projection_tree(
        self, *, company: str, nodes: list[dict], base_fiscal_year: int | None, values: dict | None
    ) -> dict: ...

    def set_projection_values(self, *, company: str, case: str, values: list[dict]) -> dict: ...

    def set_projection_reasoning(
        self, *, company: str, lens: str | None, rationale: str | None, basis: dict | None
    ) -> dict: ...

    def settle_projection(self, *, company: str) -> dict: ...

    def read_projection(self, *, company: str) -> dict: ...

    def read_projection_tracking(self, *, company: str) -> dict: ...

    def list_projections(
        self, *, query: str | None, case: str | None, status: str | None, min_return_pct: float | None,
        limit: int, offset: int,
    ) -> dict: ...
