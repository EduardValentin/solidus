from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from research_data.aggregate.tables.company import METRIC_PREFIX, CompanyData, date_text, line_cell, metric_note
from research_data.aggregate.tables.model import BuiltTable, Cell, figure_cell
from research_data.aggregate.tables.names import LINE_ITEM_NAMES, METRIC_NAMES, METRIC_UNITS
from research_data.domain.line_items import REGISTRY

FURTHEST_PAIRING_DAYS = 200
PEER_GROWTH_ROWS = (
    "m:revenue_growth_pct", "m:revenue_growth_3y_pct", "m:revenue_growth_5y_pct", "m:eps_growth_pct",
    "m:fcf_growth_pct",
)
PEER_MARGIN_ROWS = (
    "revenue", "m:gross_margin_pct", "m:operating_margin_pct", "m:net_margin_pct", "m:fcf_margin_pct",
)
PEER_RETURN_ROWS = ("m:roic_pct", "m:roe_pct", "m:net_debt_to_ebitda", "m:fcf_conversion_pct")


def _year_ends(data: CompanyData) -> dict[int, date]:
    return {value.fiscal_year: value.period_end for value in data.values if value.period_type == "FY"}


def paired_fiscal_year(subject_end: date, peer_year_ends: Mapping[int, date]) -> int | None:
    if not peer_year_ends:
        return None
    year, end = min(peer_year_ends.items(), key=lambda item: (abs((item[1] - subject_end).days), -item[1].toordinal()))
    return year if abs((end - subject_end).days) <= FURTHEST_PAIRING_DAYS else None


@dataclass(frozen=True)
class _Column:
    data: CompanyData
    fiscal_year: int | None
    heading: str


def _column(data: CompanyData, fiscal_year: int | None) -> _Column:
    if fiscal_year is None:
        return _Column(data, None, data.ticker)
    end = _year_ends(data)[fiscal_year]
    return _Column(data, fiscal_year, f"{data.ticker}, year ended {date_text(end)} (fiscal {fiscal_year})")


def _cell(key: str, column: _Column) -> Cell:
    if key.startswith(METRIC_PREFIX):
        metric = key[len(METRIC_PREFIX):]
        value = next((m.value for m in column.data.metrics
                      if (m.metric, m.period_type, m.fiscal_year) == (metric, "FY", column.fiscal_year)), None)
        return figure_cell(value, METRIC_UNITS[metric])
    value = next((v for v in column.data.values
                  if (v.line_item, v.period_type, v.fiscal_year) == (key, "FY", column.fiscal_year)), None)
    return line_cell(value, REGISTRY[key].unit)


def _row_name(key: str) -> str:
    return METRIC_NAMES[key[len(METRIC_PREFIX):]] if key.startswith(METRIC_PREFIX) else LINE_ITEM_NAMES[key]


def _zero_counted_notes(row_keys: Sequence[str], columns: Sequence[_Column]) -> list[str]:
    zero_counted: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    metrics = {key[len(METRIC_PREFIX):] for key in row_keys if key.startswith(METRIC_PREFIX)}
    for column in columns:
        for m in column.data.metrics:
            if m.metric in metrics and m.period_type == "FY" and m.fiscal_year == column.fiscal_year \
                    and m.inputs_not_reported:
                zero_counted.setdefault((m.metric, m.inputs_not_reported), []).append(column.data.ticker)
    return [metric_note(metric, inputs, tickers) for (metric, inputs), tickers in zero_counted.items()]


def _peer_table(subject: CompanyData, peers: Sequence[CompanyData], name: str, title: str,
                row_keys: Sequence[str]) -> BuiltTable:
    subject_ends = _year_ends(subject)
    latest = max(subject_ends, default=None)
    columns = [_column(subject, latest)]
    unpaired = []
    for peer in peers:
        year = paired_fiscal_year(subject_ends[latest], _year_ends(peer)) if latest is not None else None
        columns.append(_column(peer, year))
        if year is None and latest is not None:
            unpaired.append(f"{peer.ticker} has no fiscal year ending within {FURTHEST_PAIRING_DAYS} days of "
                            f"{date_text(subject_ends[latest])}.")
    rows = tuple((Cell(_row_name(key)), *(_cell(key, column) for column in columns)) for key in row_keys)
    notes = (*unpaired, *_zero_counted_notes(row_keys, columns))
    return BuiltTable(name, title, ("", *(column.heading for column in columns)), rows, notes)


def peer_growth(subject: CompanyData, peers: Sequence[CompanyData]) -> BuiltTable:
    return _peer_table(subject, peers, "peer_growth", "Growth beside peers (percent)", PEER_GROWTH_ROWS)


def peer_margins(subject: CompanyData, peers: Sequence[CompanyData]) -> BuiltTable:
    return _peer_table(subject, peers, "peer_margins", "Margins beside peers (millions of US dollars and percentages)",
                       PEER_MARGIN_ROWS)


def peer_returns(subject: CompanyData, peers: Sequence[CompanyData]) -> BuiltTable:
    return _peer_table(subject, peers, "peer_returns", "Returns beside peers (percentages and ratios)",
                       PEER_RETURN_ROWS)
