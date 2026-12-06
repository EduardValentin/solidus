from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace

from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries

RESOLVED = "resolved"
COMPUTED = "computed"
UNMAPPED = "unmapped"

LabelAndUnit = tuple[str, str]


def status_of(value: float | None, valued_status: str) -> str:
    return UNMAPPED if value is None else valued_status


def series_by_address(points: Iterable[tuple[FigureAddress, FigurePoint]],
                      describe: Callable[[FigureAddress], LabelAndUnit]) -> dict[FigureAddress, FigureSeries]:
    grouped: dict[FigureAddress, list[FigurePoint]] = defaultdict(list)
    for address, point in points:
        grouped[address].append(point)
    return {address: FigureSeries(address, *describe(address), _ordered(found))
            for address, found in grouped.items()}


def without_points(every: Mapping[FigureAddress, FigureSeries]) -> list[FigureSeries]:
    return [replace(series, points=()) for series in every.values()]


def _ordered(points: Iterable[FigurePoint]) -> tuple[FigurePoint, ...]:
    return tuple(sorted(points, key=_period_order))


def _period_order(point: FigurePoint) -> tuple[int, bool, int]:
    return point.fiscal_year, point.fiscal_quarter is not None, point.fiscal_quarter or 0
