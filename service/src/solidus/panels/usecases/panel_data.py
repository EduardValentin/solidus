import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from itertools import pairwise

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource, UnknownFigure
from solidus.figure_addresses.usecases.facade import addresses, resolve
from solidus.figures.facade import a_year_before, evaluate, index_100, parse, share_of_total, yoy_growth
from solidus.kernel.facade import (
    FigureAddress,
    FigurePoint,
    FigureSeries,
    PERIOD_TYPES,
    YearEndChange,
)
from solidus.panels.ports.facade import FigureName, PanelDescription, PanelRefused, SeriesSpec, StoredPanel
from solidus.panels.usecases.basis import ANNUAL, basis_of, SWITCHES
from solidus.panels.usecases.gaps import figures_of, figures_of_rows, gap_line, gap_notes, LineItemGaps
from solidus.panels.usecases.headline import (
    breakdown_summary,
    compared_with,
    headline_of,
    leads,
    table_headline,
)
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.latest_periods import latest_period, period_ends
from solidus.panels.usecases.overview import conversion, valuations
from solidus.panels.usecases.panel_rules import (
    BUILT_TABLE,
    EVERY_MEMBER,
    INDEX_100,
    is_bar_over_a_breakdown,
    is_every_member,
    LATEST,
    plain_label,
    SHARE_OF_TOTAL,
    unit_after,
    YOY_GROWTH,
)
from solidus.panels.usecases.periods import Ends, Period, period_label, time_order
from solidus.panels.usecases.validation import described_stored_panel
from solidus.reports.tables.facade import figure_text

MOST_PERIODS = 200
PERIOD_WORDS = {"FY": "annual", "Q": "quarterly", "TTM": "trailing twelve month"}
NOT_AVAILABLE = "not available for this company"

TableData = Callable[[str, str], dict]
Points = Mapping[Period, FigurePoint]


@dataclass(frozen=True)
class _DrawnSeries:
    spec: SeriesSpec
    label: str
    unit: str | None
    points: Points = field(default_factory=dict)
    missing: str | None = None


def panel_data(stored: StoredPanel, *, company: str, reader: StoreReader, sources: Sequence[FigureSource],
               table_data: TableData, line_item_gaps: LineItemGaps, period_type: str, limit: int,
               title: str | None = None) -> dict:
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
        "headline": None,
        "members": None,
        "table": None,
        "gap": None,
        "gap_notes": [],
        "unavailable": None,
    }
    try:
        panel = described_stored_panel(stored)
    except PanelRefused as refused:
        return answer | {"unavailable": str(refused)}
    basis = basis_of(panel, HeldFigures(sources, company))
    if basis == ANNUAL:
        period_type = "FY"
    answer |= {"period_type": period_type, "follows_period_switch": basis == SWITCHES}
    if panel.type == BUILT_TABLE:
        answer |= _table_answer(panel, company, reader, table_data)
        shown = figures_of_rows(answer["table"]) if answer["table"] else []
    else:
        changes = reader.year_end_changes(company)
        answer |= _series_answer(panel, _FigureReader(company, sources, period_type), reader, company, limit, changes)
        shown = figures_of(panel)
    if is_bar_over_a_breakdown(panel) and answer["series"][0]["missing"] is None:
        answer |= _breakdown_answer(panel, company, reader, table_data)
    if basis == ANNUAL or basis == SWITCHES and period_type == "FY":
        # A panel that answers no period at all says why with every year's gap
        answered = {period["fiscal_year"] for period in answer["periods"]} or None
        answer |= {"gap_notes": gap_notes(shown, line_item_gaps(reader, company), reader.metrics(company), answered)}
    crossed = []
    if answer["table"] is None:
        ends = [date.fromisoformat(period["period_end"]) for period in answer["periods"] if period["period_end"]]
        crossed = [{"text": change.short_sentence, "fiscal_years": [change.year_before, change.year_after],
                    "kind": "year_end"}
                   for change in reader.year_end_changes(company)
                   if any(change.lies_between(*each) for each in pairwise(ends))]
    line = " ".join(filter(None, [gap_line(answer["gap_notes"]), *(note["text"] for note in crossed)]))
    answer |= {"gap": line or None, "gap_notes": [*answer["gap_notes"], *crossed]}
    if stored.template_id and answer["periods"]:
        if stored.key == "revenue_and_margins":
            answer["conversion"] = conversion(reader, company, period_type, answer["periods"][-1])
        if stored.key == "cash_and_long_term_debt" and period_type == "FY":
            answer["valuations"] = valuations(reader, company, answer["periods"])
    return answer


def _table_answer(panel: PanelDescription, company: str, reader: StoreReader, table_data: TableData) -> dict:
    name = table_name(panel, reader, company)
    if name is None:
        return {"unavailable": f"{company} has no stored quarter"}
    try:
        table = table_data(company, name)
    except ValueError as cannot_build:
        return {"unavailable": str(cannot_build)}
    return {"headline": table_headline(table, latest_period(reader, company, "FY"),
                                       period_ends(reader, company)), "table": table}


def table_name(panel: PanelDescription, reader: StoreReader, company: str) -> str | None:
    """The catalogue table a panel shows, with its argument, or nothing where it shows none."""
    if is_bar_over_a_breakdown(panel):
        return f"revenue_by_{panel.series[0].figure.name.removesuffix(EVERY_MEMBER).removesuffix('s')}"
    if panel.argument != LATEST:
        return panel.table if panel.argument is None else f"{panel.table} {panel.argument}"
    quarter = _latest_quarter(reader, company)
    return None if quarter is None else f"{panel.table} {quarter}"


def _breakdown_answer(panel: PanelDescription, company: str, reader: StoreReader, table_data: TableData) -> dict:
    breakdown = panel.series[0].figure.name.removesuffix(EVERY_MEMBER)
    summary = breakdown_summary([row for row in reader.breakdown_figures(company) if row.breakdown == breakdown],
                                latest_period(reader, company, "FY"))
    try:
        return summary | {"table": table_data(company, table_name(panel, reader, company))}
    except ValueError:
        return summary


def _latest_quarter(reader: StoreReader, company: str) -> str | None:
    latest = latest_period(reader, company, "Q")
    return None if latest is None else f"FY{latest[0]}Q{latest[1]}"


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
        except UnknownFigure:
            return [_DrawnSeries(spec, spec.label or plain_label(spec), spec.unit,
                                 missing=_missing_words(self._company, spec, self.period_of(spec)))]

    def _resolve(self, figure: FigureName, spec: SeriesSpec) -> FigureSeries:
        return resolve(self._sources, FigureAddress(self._company, figure.source, figure.name, self.period_of(spec)))

    def period_of(self, spec: SeriesSpec) -> str:
        return spec.period_type or self._period_type

    def _members(self, spec: SeriesSpec) -> list[_DrawnSeries]:
        prefix = spec.figure.name.removesuffix("*")
        own_sources = [source for source in self._sources if source.name == spec.figure.source]
        names = [each.address.name for each in addresses(own_sources, self._company)
                 if each.address.name.startswith(prefix) and each.address.period_type == self.period_of(spec)]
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
        periods = _periods_of(inputs.values())
        ends = {period: _period_end(period, list(inputs.values())) for period in periods}
        for period in periods:
            value = evaluate(formula, _values_at(period, inputs), _values_at(a_year_before(period, ends), inputs))
            points[period] = _computed_point(period, value, inputs.values())
        return _DrawnSeries(spec, spec.label, spec.unit, points)


def _missing_words(company: str, spec: SeriesSpec, period_type: str) -> str:
    if is_every_member(spec.figure):
        breakdown = spec.figure.name.removesuffix(EVERY_MEMBER)
        kind = "sales channel" if breakdown == "channels" else breakdown.removesuffix("s")
        yearly = "" if period_type == "FY" else f"{PERIOD_WORDS[period_type]} "
        return f"{company} has no {yearly}revenue breakdown by {kind}."
    return f"{company} has no {PERIOD_WORDS[period_type]} figure for this."


def _by_period(series: FigureSeries) -> Points:
    return {(point.fiscal_year, point.fiscal_quarter): point for point in series.points}


def _value_at(period: Period | None, points: Points) -> float | None:
    return points[period].value if period in points else None


def _values_at(period: Period | None, inputs: Mapping[str, Points]) -> dict[str, float | None]:
    return {name: _value_at(period, points) for name, points in inputs.items()}


def _periods_of(every: Sequence[Points]) -> list[Period]:
    return sorted({period for points in every for period in points}, key=time_order)


def _period_end(period: Period, every: Sequence[Points]) -> date | None:
    return next((points[period].period_end for points in every
                 if period in points and points[period].period_end is not None), None)


def _computed_point(period: Period, value: float | None, every: Sequence[Points]) -> FigurePoint:
    if value is not None and not math.isfinite(value):
        value = None
    return FigurePoint(*period, _period_end(period, every), value, "unmapped" if value is None else "computed")


def _series_answer(panel: PanelDescription, figures: _FigureReader, reader: StoreReader, company: str,
                   limit: int, year_end_changes: Sequence[YearEndChange]) -> dict:
    every = [drawn for spec in panel.series for drawn in figures.drawn(spec)]
    periods = _periods_of([each.points for each in every])
    shown = periods[-min(max(limit, 1), MOST_PERIODS):]
    every = _with_shares([_with_growth(each) for each in every], periods)
    every = [_with_index(each, shown) for each in every]
    return {
        "periods": _period_answers(shown, [each.points for each in every], year_end_changes),
        "more_periods": len(periods) - len(shown),
        "series": [_drawn_answer(each, shown) for each in every],
        "headline": None if is_bar_over_a_breakdown(panel) else _headline(panel, every, figures, reader, company),
        "unavailable": NOT_AVAILABLE if all(each.missing for each in every) else None,
    }


def _headline(panel: PanelDescription, every: Sequence[_DrawnSeries], figures: _FigureReader, reader: StoreReader,
              company: str) -> dict | None:
    leading = [each for each in every if leads(panel.type, each.spec)]
    lead = next((each for each in leading if _has_value(each)), leading[0])
    return headline_of(lead.label, unit_after(lead.spec.transform, lead.unit),
                       {period: point.value for period, point in lead.points.items()},
                       company_latest=latest_period(reader, company, figures.period_of(lead.spec)),
                       earlier=compared_with(lead.spec), ends=_ends_of(lead.points))


def _ends_of(points: Points) -> Ends:
    return {period: point.period_end for period, point in points.items()}


def _has_value(series: _DrawnSeries) -> bool:
    return any(point.value is not None for point in series.points.values())


def _with_values(series: _DrawnSeries, periods: Sequence[Period], values: Sequence[float | None]) -> _DrawnSeries:
    points = {period: _computed_point(period, value, [series.points]) for period, value in zip(periods, values)}
    return replace(series, points=points)


def _with_growth(series: _DrawnSeries) -> _DrawnSeries:
    if series.spec.transform != YOY_GROWTH:
        return series
    periods = list(series.points)
    ends = _ends_of(series.points)
    values = [_value_at(period, series.points) for period in periods]
    a_year_earlier = [_value_at(a_year_before(period, ends), series.points) for period in periods]
    return _with_values(series, periods, yoy_growth(values, a_year_earlier))


def _with_shares(every: Sequence[_DrawnSeries], periods: Sequence[Period]) -> list[_DrawnSeries]:
    parts = [each for each in every if each.spec.transform == SHARE_OF_TOTAL]
    shares = iter(share_of_total([[_value_at(period, each.points) for period in periods] for each in parts]))
    return [_with_values(each, periods, next(shares)) if each.spec.transform == SHARE_OF_TOTAL else each
            for each in every]


def _with_index(series: _DrawnSeries, shown: Sequence[Period]) -> _DrawnSeries:
    if series.spec.transform != INDEX_100:
        return series
    return _with_values(series, shown, index_100([_value_at(period, series.points) for period in shown]))


def _period_answers(shown: Sequence[Period], every: Sequence[Points], changes: Sequence[YearEndChange]) -> list[dict]:
    ends = [_period_end(period, every) for period in shown]
    transitions = [None, *(_transition_between(earlier, later, changes) for earlier, later in pairwise(ends))]
    return [_period_answer(*each) for each in zip(shown, ends, transitions)]


def _transition_between(earlier: date | None, later: date | None, changes: Sequence[YearEndChange]) -> str | None:
    if earlier is None or later is None:
        return None
    return next((change.transition for change in changes if change.lies_between(earlier, later)), None)


def _period_answer(period: Period, end: date | None, after_transition: str | None) -> dict:
    year, quarter = period
    return {
        "fiscal_year": year,
        "fiscal_quarter": quarter,
        "period_end": None if end is None else end.isoformat(),
        "label": period_label(period),
        "after_transition": after_transition,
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
