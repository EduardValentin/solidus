from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import asdict

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.explanations.ports.facade import Entry, ENTRY_KINDS, MeaningSource
from solidus.explanations.usecases.catalogue import entries, entry
from solidus.explanations.usecases.history import history
from solidus.explanations.usecases.peer_values import peer_values
from solidus.explanations.usecases.worked_formula import worked_formula
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.facade import resolve
from solidus.kernel.facade import FigureAddress, LINE_ITEM_NAMES, METRIC_NAMES, short_label, ticker_symbol

MAXIMUM_ENTRIES = 200
_FIGURE_NAMES = {"line_item": LINE_ITEM_NAMES, "metric": METRIC_NAMES}


class ExplanationService:
    def __init__(self, storage: Storage, sources_of: Callable[[StoreReader], Sequence[FigureSource]],
                 meanings: Sequence[MeaningSource]) -> None:
        self._storage = storage
        self._sources_of = sources_of
        self._meanings = meanings

    def explain_figure(self, *, ticker: str, source: str, name: str, period_type: str) -> dict:
        address = FigureAddress(ticker_symbol(ticker), source, name, period_type)
        with closing(self._storage.open_read_only()) as reader, reader.transaction():
            if reader.known_company(address.company) is None:
                raise UnknownFigure(f"{address.company} is not loaded")
            sources = self._sources_of(reader)
            series = resolve(sources, address)
            explained = self._entry_of(address)
            return {
                "address": asdict(address),
                "label": series.label,
                "unit": series.unit,
                "entry": None if explained is None else _entry_answer(explained),
                "formula": worked_formula(sources, reader.metrics(address.company), address),
                "history": history(sources, series),
                "peers": peer_values(reader, sources, address, series.unit),
            }

    def list_explanations(self, *, kind: str, limit: int, offset: int) -> dict:
        if kind not in ENTRY_KINDS:
            raise ValueError(f"{kind} is not a kind of explanation; use one of {', '.join(ENTRY_KINDS)}")
        if not 1 <= limit <= MAXIMUM_ENTRIES:
            raise ValueError(f"limit must be between 1 and {MAXIMUM_ENTRIES}")
        if offset < 0:
            raise ValueError("offset must be 0 or more")
        found = list(entries(kind).items())
        return {
            "kind": kind,
            "entries": [{"key": key, "label": _label_of(kind, key, each), **_entry_answer(each)}
                        for key, each in found[offset:offset + limit]],
            "more": max(0, len(found) - offset - limit),
        }

    def _entry_of(self, address: FigureAddress) -> Entry | None:
        for meanings in self._meanings:
            if meanings.source == address.source:
                meaning = meanings.meaning(address.company, address.name)
                if meaning is not None:
                    return meaning
        return _stored_entry(address)


def _stored_entry(address: FigureAddress) -> Entry | None:
    match address.source:
        case "line_item" | "metric":
            return entry(address.source, address.name)
        case "breakdown":
            return entry("breakdown", address.name.partition("/")[0])
        case _:
            return entry("source", address.source)


def _entry_answer(explained: Entry) -> dict:
    return {"what": explained.what, "why_it_matters": explained.why_it_matters, "watch_out": explained.watch_out}


def _label_of(kind: str, key: str, explained: Entry) -> str | None:
    return short_label(_FIGURE_NAMES[kind][key]) if kind in _FIGURE_NAMES else explained.label
