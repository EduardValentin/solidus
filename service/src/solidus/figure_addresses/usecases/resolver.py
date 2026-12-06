from collections.abc import Sequence

from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.kernel.facade import PERIOD_TYPES, FigureAddress, FigureSeries


def resolve(sources: Sequence[FigureSource], address: FigureAddress) -> FigureSeries:
    source = next((candidate for candidate in sources if candidate.name == address.source), None)
    if source is None:
        names = ", ".join(candidate.name for candidate in sources)
        raise UnknownFigure(f"{address.source} is not a figure source; use one of {names}")
    if address.period_type not in PERIOD_TYPES:
        raise ValueError("period_type must be one of FY, Q, TTM")
    series = source.series(address)
    if series is None:
        raise UnknownFigure(
            f"{address.company} has no {address.source} figure named {address.name} "
            f"with period type {address.period_type}"
        )
    return series


def addresses(sources: Sequence[FigureSource], company: str) -> list[FigureSeries]:
    return [
        series
        for source in sources
        for series in sorted(
            source.addresses(company),
            key=lambda each: (each.address.name, PERIOD_TYPES.index(each.address.period_type)),
        )
    ]
