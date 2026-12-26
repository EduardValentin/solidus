import threading
from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from datetime import datetime

from solidus.kernel.facade import StoredProjection


class _InMemoryProjectionWriter:
    def __init__(self, held: StoredProjection | None) -> None:
        self.held = held

    def stored(self) -> StoredProjection | None:
        return deepcopy(self.held)

    def replace(self, projection: StoredProjection) -> None:
        base_year = projection.base_year if projection.results else {}
        names = {node.name for node in projection.tree.nodes}
        basis = {name: text for name, text in projection.basis.items() if name in names}
        self.held = deepcopy(replace(projection, base_year=base_year, basis=basis))

    def mark_settled(self, at: datetime) -> None:
        if self.held is not None:
            self.held = replace(self.held, settled_at=at)


class InMemoryProjectionStore:
    def __init__(self) -> None:
        self._projections: dict[str, StoredProjection] = {}
        self._lock = threading.Lock()

    def stored(self, company: str) -> StoredProjection | None:
        return deepcopy(self._projections.get(company))

    def every_stored(self) -> list[StoredProjection]:
        return [self.stored(company) for company in sorted(self._projections)]

    @contextmanager
    def writing(self, company: str) -> Iterator[_InMemoryProjectionWriter]:
        with self._lock:
            writer = _InMemoryProjectionWriter(self.stored(company))
            yield writer
            if writer.held is not None:
                self._projections[company] = writer.held
