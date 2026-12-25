from typing import Protocol

from solidus.explanations.ports.entries import Entry
from solidus.kernel.facade import FigureSourceName


class MeaningSource(Protocol):
    source: FigureSourceName

    def meaning(self, company: str, name: str) -> Entry | None: ...
