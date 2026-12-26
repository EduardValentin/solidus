from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from solidus.collection.ports.facade import Storage
from solidus.kernel.facade import PROJECTION_CASES, StoredProjection, ticker_symbol
from solidus.projections.ports.facade import ProjectionStore, ProseCheck, ReportedFigures
from solidus.projections.usecases.base_year import base_values, company_names, read_company, require_loaded, tracked_series
from solidus.projections.usecases.given import (
    base_year_problems,
    case_problems,
    entry_problems,
    list_problems,
    node_problems,
    read_entries,
    read_nodes,
    read_values,
    values_problems,
)
from solidus.projections.usecases.listing import projection_list
from solidus.projections.usecases.reading import projection_answer
from solidus.projections.usecases.reasoning import set_reasoning
from solidus.projections.usecases.saving import refuse_any, required_projection, saved_tree, with_case_values
from solidus.projections.usecases.tracking import projection_tracking

MAXIMUM_NODES = 60


class ProjectionService:
    def __init__(self, store: ProjectionStore, storage: Storage, figures: ReportedFigures,
                 now: Callable[[], datetime], prose: ProseCheck) -> None:
        self._store = store
        self._storage = storage
        self._figures = figures
        self._now = now
        self._prose = prose

    def save_projection_tree(
        self, *, company: str, nodes: list[dict], base_fiscal_year: int | None, values: dict | None,
    ) -> dict:
        ticker = ticker_symbol(company)
        if isinstance(nodes, list) and len(nodes) > MAXIMUM_NODES:
            refuse_any([f"the tree has {len(nodes)} nodes; a tree holds at most {MAXIMUM_NODES}"])
        refuse_any([*values_problems(values), *node_problems(nodes), *base_year_problems(base_fiscal_year)])
        with self._store.writing(ticker) as writer:
            saved = saved_tree(
                writer.stored(), read_nodes(ticker, nodes), base_fiscal_year, read_values(values),
                read_company(self._storage, ticker), self._figures, self._now())
            writer.replace(saved)
        return projection_answer(saved)

    def set_projection_values(self, *, company: str, case: str, values: list[dict]) -> dict:
        ticker = ticker_symbol(company)
        refuse_any(case_problems(case) or entry_problems(case, values))
        with self._store.writing(ticker) as writer:
            held = required_projection(ticker, writer.stored())
            changed = with_case_values(
                held, case, read_entries(values), read_company(self._storage, ticker), self._figures, self._now())
            writer.replace(changed)
        return projection_answer(changed)

    def set_projection_reasoning(
        self, *, company: str, lens: str | None, rationale: str | None, basis: dict | None,
    ) -> dict:
        changed = set_reasoning(self._store, self._prose, ticker_symbol(company), self._now(), lens=lens,
                                rationale=rationale, basis=basis)
        return self._answer(changed)

    def settle_projection(self, *, company: str) -> dict:
        ticker = ticker_symbol(company)
        with self._store.writing(ticker) as writer:
            held = required_projection(ticker, writer.stored())
            refuse_any([
                f"the {case} case has no values, so the projection cannot be settled; "
                "set them with set_projection_values"
                for case in PROJECTION_CASES if case not in held.values
            ])
            settled = replace(held, settled_at=self._now())
            writer.mark_settled(settled.settled_at)
        return projection_answer(settled)

    def read_projection(self, *, company: str) -> dict:
        ticker = ticker_symbol(company)
        return self._answer(required_projection(ticker, self._store.stored(ticker)))

    def _answer(self, held: StoredProjection) -> dict:
        if not held.results:
            nodes = held.tree.nodes
            reported = base_values(nodes, tracked_series(self._figures, nodes), held.tree.base_fiscal_year)
            held = replace(held, base_year=reported)
        return projection_answer(held)

    def read_projection_tracking(self, *, company: str) -> dict:
        ticker = ticker_symbol(company)
        require_loaded(self._storage, ticker)
        held = required_projection(ticker, self._store.stored(ticker))
        return projection_tracking(held, self._figures.series)

    def list_projections(
        self, *, query: str | None, case: str | None, status: str | None, min_return_pct: float | None,
        limit: int, offset: int,
    ) -> dict:
        chosen = case or "base"
        refuse_any(list_problems(chosen, status, limit, offset))
        return projection_list(
            self._store.every_stored(), company_names(self._storage), self._figures.series, query=query,
            case=chosen, status=status, min_return_pct=min_return_pct, limit=limit, offset=offset)

