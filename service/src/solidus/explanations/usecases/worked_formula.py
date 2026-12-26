import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

from solidus.explanations.usecases.catalogue import entry
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.figure_addresses.usecases.facade import resolve
from solidus.figures.facade import a_year_before, four_quarters_a_year_before, GROWTH_FIGURES, names, parse
from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries, MetricValue, REGISTRY
from solidus.reports.tables.facade import figure_text

_NO_POINT = FigurePoint(0, None, None, None, "unmapped")
_GROWTH_FIGURE_OF = {f"{figure}_growth_pct": figure for figure in GROWTH_FIGURES}


@dataclass(frozen=True)
class _Input:
    series: FigureSeries
    label: str
    value: float | None
    status: str
    counted_as_zero: bool = False


def worked_formula(sources: Sequence[FigureSource], metrics: Sequence[MetricValue],
                   address: FigureAddress) -> dict | None:
    row = _latest_valued_row(metrics, address) if address.source == "metric" else None
    text = None if row is None else _text_of(row)
    if row is None or text is None:
        return None
    figure = _GROWTH_FIGURE_OF.get(row.metric)
    if figure is None:
        inputs = [_input(sources, address, row, name) for name in names(parse(text))]
    else:
        inputs = [_input(sources, address, row, figure), _year_before(sources, address, row, figure)]
    return {
        "text": _in_words(text, {each.series.address.name: each.series.label for each in inputs}),
        "fiscal_year": row.fiscal_year,
        "fiscal_quarter": row.fiscal_quarter,
        "inputs": [_input_answer(each) for each in inputs],
        "result": row.value,
        "result_text": figure_text(row.value, resolve(sources, address).unit),
    }


def _in_words(formula: str, labels: dict[str, str]) -> str:
    spelled = re.sub(r"prior\((\w+)\)", lambda found: f"{labels[found[1]]} a year before", formula)
    spelled = re.sub(r"\b[a-z_]+\b", lambda found: labels.get(found[0], found[0]), spelled)
    return spelled.replace(" * ", " × ").replace(" / ", " ÷ ").replace(" - ", " − ")


def _latest_valued_row(metrics: Sequence[MetricValue], address: FigureAddress) -> MetricValue | None:
    valued = (row for row in metrics
              if (row.metric, row.period_type) == (address.name, address.period_type) and row.value is not None)
    return max(valued, key=lambda row: (row.fiscal_year, row.fiscal_quarter or 0), default=None)


def _text_of(row: MetricValue) -> str | None:
    explained = entry("metric", row.metric)
    texts = () if explained is None else explained.formulas
    return next((text for text in texts if set(names(parse(text))) == set(row.inputs)), None)


def _input(sources: Sequence[FigureSource], address: FigureAddress, row: MetricValue, name: str) -> _Input:
    series = _input_series(sources, address, name)
    point = _point_at(series, row.fiscal_year, row.fiscal_quarter)
    return _Input(series, series.label, point.value, point.status, name in row.inputs_not_reported)


def _year_before(sources: Sequence[FigureSource], address: FigureAddress, row: MetricValue, figure: str) -> _Input:
    series = _input_series(sources, address, figure)
    label = f"{series.label}, a year before"
    period = (row.fiscal_year, row.fiscal_quarter)
    ends = {(point.fiscal_year, point.fiscal_quarter): point.period_end for point in series.points}
    before = a_year_before(period, ends)
    point = _NO_POINT if before is None else _point_at(series, *before)
    if point.value is None and address.period_type == "TTM":
        quarters = _input_series(sources, replace(address, period_type="Q"), figure)
        return _Input(series, label, _sum_of_four_quarters(quarters, ends.get(period)), "computed")
    return _Input(series, label, point.value, point.status)


def _input_series(sources: Sequence[FigureSource], address: FigureAddress, name: str) -> FigureSeries:
    return resolve(sources, replace(address, source="line_item" if name in REGISTRY else "metric", name=name))


def _point_at(series: FigureSeries, fiscal_year: int, fiscal_quarter: int | None) -> FigurePoint:
    found = (point for point in series.points
             if (point.fiscal_year, point.fiscal_quarter) == (fiscal_year, fiscal_quarter))
    return next(found, FigurePoint(fiscal_year, fiscal_quarter, None, None, "unmapped"))


def _sum_of_four_quarters(series: FigureSeries, end: date | None) -> float | None:
    ends = {(point.fiscal_year, point.fiscal_quarter): point.period_end for point in series.points if point.period_end}
    quarters = None if end is None else four_quarters_a_year_before(end, ends)
    if quarters is None:
        return None
    values = [_point_at(series, *quarter).value for quarter in quarters]
    return None if None in values else sum(values)


def _input_answer(found: _Input) -> dict:
    return {
        "name": found.series.address.name,
        "label": found.label,
        "unit": found.series.unit,
        "value": found.value,
        "status": found.status,
        "counted_as_zero": found.counted_as_zero,
        "text": figure_text(found.value, found.series.unit, found.status),
    }
