from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol

from solidus.kernel.facade import StoredProjection


class ProjectionWriter(Protocol):
    def stored(self) -> StoredProjection | None: ...

    def replace(self, projection: StoredProjection) -> None: ...

    def mark_settled(self, at: datetime) -> None: ...


class ProjectionStore(Protocol):
    def stored(self, company: str) -> StoredProjection | None: ...

    def every_stored(self) -> list[StoredProjection]: ...

    def writing(self, company: str) -> AbstractContextManager[ProjectionWriter]:
        """One transaction that takes the company lock first; raises DatabaseBusy."""
        ...
