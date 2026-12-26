from solidus.kernel.facade import PROJECTION_CASES, VerdictInputs
from solidus.projections.ports.facade import ProjectionStore
from solidus.projections.usecases.reading import state
from solidus.research_items.ports.facade import VerdictInputsSource


class ProjectionVerdictInputs(VerdictInputsSource):
    def __init__(self, store: ProjectionStore) -> None:
        self._store = store

    def inputs(self, company: str) -> VerdictInputs | None:
        projection = self._store.stored(company)
        if projection is None:
            return None
        returns = {
            case: projection.results[case].yearly_return_pct if case in projection.results else None
            for case in PROJECTION_CASES
        }
        return VerdictInputs(
            state(projection), projection.lens, projection.settled_at, projection.changed_at, returns)
