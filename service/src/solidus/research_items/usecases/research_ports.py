from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.research_items.ports.facade import PanelsOf, ResearchStore, VerdictInputsSource


@dataclass(frozen=True)
class ResearchPorts:
    research: ResearchStore
    storage: Storage
    sources_of: Callable[[StoreReader], Sequence[FigureSource]]
    now: Callable[[], datetime]
    panels_of: PanelsOf
    verdict_inputs: VerdictInputsSource


@contextmanager
def reading(ports: ResearchPorts) -> Iterator[StoreReader]:
    with closing(ports.storage.open_read_only()) as reader, reader.transaction():
        yield reader
