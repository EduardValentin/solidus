from collections.abc import Sequence
from dataclasses import replace

from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.facade import resolve
from solidus.figures.facade import place
from solidus.kernel.facade import FigurePoint, FigureSeries
from solidus.reports.tables.facade import figure_text

LONGEST_HISTORY = 10
SHORTEST_HISTORY = 3


def history(sources: Sequence[FigureSource], asked: FigureSeries) -> dict | None:
    series = _annual_or_asked(sources, asked)
    points = [point for point in series.points if point.value is not None][-LONGEST_HISTORY:]
    if len(points) < SHORTEST_HISTORY:
        return None
    found = place([point.value for point in points])
    return {
        "period_type": series.address.period_type,
        "periods": len(points),
        "lowest": _latest_with(points, found.lowest, series.unit),
        "highest": _latest_with(points, found.highest, series.unit),
        "latest": _value_and_year(points[-1], series.unit),
        "median": found.median,
        "median_text": figure_text(found.median, series.unit),
        "position": found.position,
    }


def _annual_or_asked(sources: Sequence[FigureSource], asked: FigureSeries) -> FigureSeries:
    if asked.address.period_type == "FY":
        return asked
    try:
        return resolve(sources, replace(asked.address, period_type="FY"))
    except UnknownFigure:
        return asked


def _latest_with(points: Sequence[FigurePoint], value: float, unit: str) -> dict:
    return _value_and_year(next(point for point in reversed(points) if point.value == value), unit)


def _value_and_year(point: FigurePoint, unit: str) -> dict:
    return {"value": point.value, "fiscal_year": point.fiscal_year,
            "text": figure_text(point.value, unit, point.status)}
