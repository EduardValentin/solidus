from collections.abc import Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.facade import resolve
from solidus.kernel.facade import FigureAddress, FigurePoint, KnownCompany
from solidus.reports.tables.facade import figure_text

SOURCES_SHARED_BY_COMPANIES = ("line_item", "metric")


def peer_values(reader: StoreReader, sources: Sequence[FigureSource], address: FigureAddress,
                unit: str) -> list[dict]:
    if address.source not in SOURCES_SHARED_BY_COMPANIES:
        return []
    linked = [reader.known_company(ticker) for ticker in reader.peers(address.company)]
    return [_peer_value(sources, address, unit, peer) for peer in linked if peer is not None]


def _peer_value(sources: Sequence[FigureSource], address: FigureAddress, unit: str,
                peer: KnownCompany) -> dict:
    ticker = peer.company.ticker
    latest = _latest_annual_point(sources, FigureAddress(ticker, address.source, address.name, "FY"))
    return {
        "company": ticker,
        "name": peer.company.name,
        "value": None if latest is None else latest.value,
        "fiscal_year": None if latest is None else latest.fiscal_year,
        "text": None if latest is None else figure_text(latest.value, unit, latest.status),
        "missing": _reason_missing(peer, address) if latest is None else None,
    }


def _latest_annual_point(sources: Sequence[FigureSource], address: FigureAddress) -> FigurePoint | None:
    try:
        points = resolve(sources, address).points
    except UnknownFigure:
        return None
    return next((point for point in reversed(points) if point.value is not None), None)


def _reason_missing(peer: KnownCompany, address: FigureAddress) -> str:
    if peer.loaded_at is None:
        return f"{peer.company.ticker} is not loaded"
    return f"{peer.company.ticker} has no {address.source} figure named {address.name}"
