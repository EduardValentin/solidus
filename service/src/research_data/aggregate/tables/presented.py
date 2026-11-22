from collections.abc import Sequence
from datetime import date, timedelta

from research_data.aggregate.tables.company import date_text, joined
from research_data.aggregate.tables.model import BuiltTable, Cell, figure_cell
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


def _fills_a_column(statement: str, row: FiledRow) -> bool:
    return statement == "balance" or (row.period.days or 0) >= SHORTEST_GAP_BETWEEN_YEARS.days


def _column_ends(statement: str, rows: Sequence[FiledRow]) -> list[date]:
    ends = sorted({row.period.end for row in rows if _fills_a_column(statement, row)}, reverse=True)
    if not ends:
        return []
    earlier = [end for end in ends if ends[0] - end >= SHORTEST_GAP_BETWEEN_YEARS]
    return [ends[0], *earlier[:1]]


def _longest_by_end(rows: Sequence[FiledRow]) -> dict[date, FiledRow]:
    longest: dict[date, FiledRow] = {}
    for row in rows:
        kept = longest.get(row.period.end)
        if kept is None or (row.period.days or 0) > (kept.period.days or 0):
            longest[row.period.end] = row
    return longest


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
    by_end = [_longest_by_end(by_position[position]) for position in sorted(by_position)]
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
    return BuiltTable(TABLE_NAMES[statement], title, ("", *(_heading(statement, end) for end in ends)),
                      tuple(table_rows), notes)
