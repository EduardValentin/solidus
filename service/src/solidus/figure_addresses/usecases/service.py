from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.resolver import addresses, resolve
from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries, ticker_symbol


class FigureService:
    def __init__(self, storage: Storage, sources_of: Callable[[StoreReader], Sequence[FigureSource]]) -> None:
        self._storage = storage
        self._sources_of = sources_of

    def list_figures(self, *, ticker: str) -> list[dict]:
        ticker = ticker_symbol(ticker)
        with self._sources_of_known_company(ticker) as sources:
            return [_list_entry(series) for series in addresses(sources, ticker)]

    def resolve_figure(self, *, company: str, source: str, name: str, period_type: str) -> dict:
        ticker = ticker_symbol(company)
        with self._sources_of_known_company(ticker) as sources:
            return _series_answer(resolve(sources, FigureAddress(ticker, source, name, period_type)))

    def series(self, address: FigureAddress) -> FigureSeries | None:
        try:
            with self._sources_of_known_company(address.company) as sources:
                return resolve(sources, address)
        except UnknownFigure:
            return None

    @contextmanager
    def _sources_of_known_company(self, ticker: str) -> Iterator[Sequence[FigureSource]]:
        with closing(self._storage.open_read_only()) as reader, reader.transaction():
            if reader.known_company(ticker) is None:
                raise UnknownFigure(f"{ticker} is not loaded")
            yield self._sources_of(reader)


def _address_answer(address: FigureAddress) -> dict:
    return {
        "company": address.company,
        "source": address.source,
        "name": address.name,
        "period_type": address.period_type,
    }


def _list_entry(series: FigureSeries) -> dict:
    return {"address": _address_answer(series.address), "label": series.label, "unit": series.unit}


def _series_answer(series: FigureSeries) -> dict:
    return {**_list_entry(series), "points": [_point_answer(point) for point in series.points]}


def _point_answer(point: FigurePoint) -> dict:
    return {
        "fiscal_year": point.fiscal_year,
        "fiscal_quarter": point.fiscal_quarter,
        "period_end": None if point.period_end is None else point.period_end.isoformat(),
        "value": point.value,
        "status": point.status,
    }
