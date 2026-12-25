import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.facade import addresses, resolve
from solidus.figures.facade import evaluate, index_100, parse, share_of_total, yoy_growth
from solidus.kernel.facade import FigureAddress, FigurePoint, FigureSeries, PERIOD_TYPES
from solidus.panels.ports.facade import FigureName, PanelDescription, PanelRefused, SeriesSpec, StoredPanel
from solidus.panels.usecases.panel_rules import (
    BUILT_TABLE,
    INDEX_100,
    is_every_member,
    LATEST,
    SHARE_OF_TOTAL,
    unit_after,
    YOY_GROWTH,
)
from solidus.panels.usecases.validation import described_stored_panel
from solidus.reports.tables.facade import figure_text

MOST_PERIODS = 200
NOT_AVAILABLE = "not available for this company"

TableData = Callable[[str, str], dict]
Period = tuple[int, int | None]
Points = Mapping[Period, FigurePoint]


@dataclass(frozen=True)
class _DrawnSeries:
    spec: SeriesSpec
    label: str
    unit: str | None
    points: Points = field(default_factory=dict)
    missing: str | None = None


def panel_data(stored: StoredPanel, *, company: str, reader: StoreReader, sources: Sequence[FigureSource],
               table_data: TableData, period_type: str, limit: int, title: str | None = None) -> dict:
    if period_type not in PERIOD_TYPES:
        raise ValueError(f"period_type must be one of {', '.join(PERIOD_TYPES)}")
    answer = {
        "panel_id": stored.id,
        "company": company,
        "type": stored.description.get("type"),
        "title": title or stored.description.get("title"),
        "period_type": period_type,
        "follows_period_switch": False,
        "periods": [],
        "more_periods": 0,
        "series": [],
        "table": None,
        "unavailable": None,
    }
    try:
        panel = described_stored_panel(stored)
    except PanelRefused as refused:
        return answer | {"unavailable": str(refused)}
    if panel.type == BUILT_TABLE:
        return answer | _table_answer(panel, company, reader, table_data)
    return answer | _series_answer(panel, _FigureReader(company, sources, period_type), limit)


def _table_answer(panel: PanelDescription, company: str, reader: StoreReader, table_data: TableData) -> dict:
    argument = panel.argument
    if argument == LATEST:
        argument = _latest_quarter(reader, company)
        if argument is None:
            return {"unavailable": f"{company} has no stored quarter"}
    try:
        return {"table": table_data(company, panel.table if argument is None else f"{panel.table} {argument}")}
    except ValueError as cannot_build:
        return {"unavailable": str(cannot_build)}


def _latest_quarter(reader: StoreReader, company: str) -> str | None:
    quarters = [(row.fiscal_year, row.fiscal_quarter)
                for row in (*reader.line_item_values(company), *reader.metrics(company))
                if row.period_type == "Q"]
    if not quarters:
        return None
    year, quarter = max(quarters)
    return f"FY{year}Q{quarter}"


class _FigureReader:
    def __init__(self, company: str, sources: Sequence[FigureSource], period_type: str) -> None:
        self._company = company
        self._sources = sources
        self._period_type = period_type

    def drawn(self, spec: SeriesSpec) -> list[_DrawnSeries]:
        try:
            if spec.formula is not None:
                return [self._computed(spec)]
            if is_every_member(spec.figure):
                return self._members(spec)
            figure = self._resolve(spec.figure, spec)
            return [_DrawnSeries(spec, spec.label or figure.label, figure.unit, _by_period(figure))]
        except UnknownFigure as unknown:
            name = spec.figure.name if spec.figure else spec.key
            return [_DrawnSeries(spec, spec.label or name, spec.unit, missing=str(unknown))]

    def _resolve(self, figure: FigureName, spec: SeriesSpec) -> FigureSeries:
        return resolve(self._sources, FigureAddress(self._company, figure.source, figure.name, self._period_of(spec)))

    def _period_of(self, spec: SeriesSpec) -> str:
        return spec.period_type or self._period_type

    def _members(self, spec: SeriesSpec) -> list[_DrawnSeries]:
        prefix = spec.figure.name.removesuffix("*")
        own_sources = [source for source in self._sources if source.name == spec.figure.source]
        names = [each.address.name for each in addresses(own_sources, self._company)
                 if each.address.name.startswith(prefix) and each.address.period_type == self._period_of(spec)]
        if not names:
            self._resolve(spec.figure, spec)
        return [self._member(spec, FigureName(spec.figure.source, name), name.removeprefix(prefix)) for name in names]

    def _member(self, spec: SeriesSpec, figure: FigureName, member: str) -> _DrawnSeries:
        found = self._resolve(figure, spec)
        return _DrawnSeries(replace(spec, key=f"{spec.key}/{member}", figure=figure), found.label, found.unit,
                            _by_period(found))

    def _computed(self, spec: SeriesSpec) -> _DrawnSeries:
        formula = parse(spec.formula)
        inputs = {name: _by_period(self._resolve(figure, spec)) for name, figure in spec.inputs.items()}
        points = {}
        for period in _periods_of(inputs.values()):
            value = evaluate(formula, _values_at(period, inputs), _values_at(_year_before(period), inputs))
            points[period] = _computed_point(period, value, inputs.values())
        return _DrawnSeries(spec, spec.label, spec.unit, points)


def _by_period(series: FigureSeries) -> Points:
    return {(point.fiscal_year, point.fiscal_quarter): point for point in series.points}


def _year_before(period: Period) -> Period:
    year, quarter = period
    return year - 1, quarter


def _value_at(period: Period, points: Points) -> float | None:
    return points[period].value if period in points else None


def _values_at(period: Period, inputs: Mapping[str, Points]) -> dict[str, float | None]:
    return {name: _value_at(period, points) for name, points in inputs.items()}


def _periods_of(every: Sequence[Points]) -> list[Period]:
    return sorted({period for points in every for period in points}, key=_time_order)


def _time_order(period: Period) -> tuple[int, int]:
    year, quarter = period
    after_the_fourth_quarter = 5
    return year, quarter or after_the_fourth_quarter


def _period_end(period: Period, every: Sequence[Points]) -> object:
    return next((points[period].period_end for points in every
                 if period in points and points[period].period_end is not None), None)


def _computed_point(period: Period, value: float | None, every: Sequence[Points]) -> FigurePoint:
    if value is not None and not math.isfinite(value):
        value = None
    return FigurePoint(*period, _period_end(period, every), value, "unmapped" if value is None else "computed")


def _series_answer(panel: PanelDescription, figures: _FigureReader, limit: int) -> dict:
    every = [drawn for spec in panel.series for drawn in figures.drawn(spec)]
    periods = _periods_of([each.points for each in every])
    shown = periods[-min(max(limit, 1), MOST_PERIODS):]
    every = _with_shares([_with_growth(each) for each in every], periods)
    every = [_with_index(each, shown) for each in every]
    return {
        "follows_period_switch": any(spec.period_type is None for spec in panel.series),
        "periods": [_period_answer(period, [each.points for each in every]) for period in shown],
        "more_periods": len(periods) - len(shown),
        "series": [_drawn_answer(each, shown) for each in every],
        "unavailable": NOT_AVAILABLE if all(each.missing for each in every) else None,
    }


def _with_values(series: _DrawnSeries, periods: Sequence[Period], values: Sequence[float | None]) -> _DrawnSeries:
    points = {period: _computed_point(period, value, [series.points]) for period, value in zip(periods, values)}
    return replace(series, points=points)


def _with_growth(series: _DrawnSeries) -> _DrawnSeries:
    if series.spec.transform != YOY_GROWTH:
        return series
    periods = list(series.points)
    values = [_value_at(period, series.points) for period in periods]
    year_before = [_value_at(_year_before(period), series.points) for period in periods]
    return _with_values(series, periods, yoy_growth(values, year_before))


def _with_shares(every: Sequence[_DrawnSeries], periods: Sequence[Period]) -> list[_DrawnSeries]:
    parts = [each for each in every if each.spec.transform == SHARE_OF_TOTAL]
    shares = iter(share_of_total([[_value_at(period, each.points) for period in periods] for each in parts]))
    return [_with_values(each, periods, next(shares)) if each.spec.transform == SHARE_OF_TOTAL else each
            for each in every]


def _with_index(series: _DrawnSeries, shown: Sequence[Period]) -> _DrawnSeries:
    if series.spec.transform != INDEX_100:
        return series
    return _with_values(series, shown, index_100([_value_at(period, series.points) for period in shown]))


def _period_answer(period: Period, every: Sequence[Points]) -> dict:
    year, quarter = period
    end = _period_end(period, every)
    return {
        "fiscal_year": year,
        "fiscal_quarter": quarter,
        "period_end": None if end is None else end.isoformat(),
        "label": f"FY{year}" if quarter is None else f"FY{year} Q{quarter}",
    }


def _drawn_answer(series: _DrawnSeries, shown: Sequence[Period]) -> dict:
    spec = series.spec
    unit = unit_after(spec.transform, series.unit)
    return {
        "key": spec.key,
        "label": series.label,
        "unit": unit,
        "axis": spec.axis,
        "role": spec.role,
        "figure": None if spec.figure is None else asdict(spec.figure),
        "missing": series.missing,
        "points": [_point_answer(series.points.get(period), unit) for period in shown],
    }


def _point_answer(point: FigurePoint | None, unit: str | None) -> dict:
    value, status = (None, "unmapped") if point is None else (point.value, point.status)
    return {"value": value, "status": status, "text": figure_text(value, unit or "", status)}
