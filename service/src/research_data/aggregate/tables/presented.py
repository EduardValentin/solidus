from collections.abc import Sequence
from datetime import date, timedelta

from research_data.aggregate.tables.company import date_text, joined
from research_data.aggregate.tables.model import BuiltTable, Cell, figure_cell
from research_data.domain.periods import is_annual
from research_data.domain.records import FiledRow

TABLE_NAMES = {
    "income": "income_statement_as_presented",
    "balance": "balance_sheet_as_presented",
    "cash_flow": "cash_flow_as_presented",
}
STATEMENT_NAMES = {"income": "Income statement", "balance": "Balance sheet", "cash_flow": "Cash flow statement"}
TABLE_UNITS = {"USD": "USD", "shares": "shares", "USD/shares": "USD per share"}
UNIT_TITLES = {"USD": "millions of US dollars", "USD per share": "US dollars per share", "shares": "millions of shares"}
INDENT = "  "
SHORTEST_GAP_BETWEEN_YEARS = timedelta(days=300)
SHORT_PERIOD_NOTE = "The latest annual report covers a period shorter than a fiscal year, which is not shown."


def _fills_a_column(statement: str, row: FiledRow) -> bool:
    return statement == "balance" or is_annual(row.period)


def _column_ends(statement: str, rows: Sequence[FiledRow]) -> list[date]:
    ends = sorted({row.period.end for row in rows if _fills_a_column(statement, row)}, reverse=True)
    if not ends:
        return []
    earlier = [end for end in ends if ends[0] - end >= SHORTEST_GAP_BETWEEN_YEARS]
    return [ends[0], *earlier[:1]]


def _year_by_end(statement: str, rows: Sequence[FiledRow]) -> dict[date, FiledRow]:
    chosen: dict[date, FiledRow] = {}
    for row in rows:
        kept = chosen.get(row.period.end)
        if kept is None or _preference(statement, row) > _preference(statement, kept):
            chosen[row.period.end] = row
    return chosen


def _preference(statement: str, row: FiledRow) -> tuple[bool, int]:
    return _fills_a_column(statement, row), row.period.days or 0


def _covers_a_short_period(statement: str, rows: Sequence[FiledRow], ends: Sequence[date]) -> bool:
    return any(not row.period.is_instant and not _fills_a_column(statement, row)
               and (not ends or row.period.end > ends[0]) for row in rows)


def _heading(statement: str, end: date) -> str:
    return date_text(end) if statement == "balance" else f"Year ended {date_text(end)}"


def _shown_value(row: FiledRow) -> float:
    return -row.value if row.negated else row.value


def statement_as_presented(statement: str, rows: Sequence[FiledRow], company: str) -> BuiltTable:
    shown = [row for row in rows if row.unit in TABLE_UNITS]
    ends = _column_ends(statement, shown)
    by_position: dict[int, list[FiledRow]] = {}
    for row in shown:
        if row.period.end in ends:
            by_position.setdefault(row.position, []).append(row)
    by_end = [_year_by_end(statement, by_position[position]) for position in sorted(by_position)]
    lines = [(next(iter(line.values())), line) for line in by_end]
    shallowest = min((first.depth for first, _ in lines), default=0)

    table_rows = []
    units: set[str] = set()
    for first, line in lines:
        unit = TABLE_UNITS[first.unit]
        units.add(unit)
        cells = [figure_cell(_shown_value(line[end]), unit) if end in line and _fills_a_column(statement, line[end])
                 else figure_cell(None, unit) for end in ends]
        table_rows.append((Cell(INDENT * (first.depth - shallowest) + first.label), *cells))

    unit_titles = [title for unit, title in UNIT_TITLES.items() if unit in units]
    title = f"{STATEMENT_NAMES[statement]} as presented by {company}"
    title += f" ({joined(unit_titles)})" if unit_titles else ""
    notes = () if table_rows else (
        f"The latest annual report has no {STATEMENT_NAMES[statement].lower()} the service could read.",)
    if _covers_a_short_period(statement, shown, ends):
        notes = (*notes, SHORT_PERIOD_NOTE)
    return BuiltTable(TABLE_NAMES[statement], title, ("", *(_heading(statement, end) for end in ends)),
                      tuple(table_rows), notes)
