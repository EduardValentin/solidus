from collections.abc import Mapping, Sequence
from contextlib import closing

from research_data.aggregate.annual import ANNUAL_REPORT_FORM
from research_data.aggregate.filed_statements import calculation_ancestors
from research_data.domain.expressions import concepts
from research_data.domain.line_items import REGISTRY
from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore, check_table
from research_data.usecases.context import ServiceContext

STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
BALANCE = "balance"
FOUND_STATUSES = ("resolved", "computed")
REGISTRY_ORDER = list(REGISTRY)
DEFAULT_ROWS = 200
MAXIMUM_ROWS = 1000


def read_page(
    context: ServiceContext, *, subject: str, table: str, ticker: str | None = None,
    filters: Mapping[str, object] | None = None, limit: int = DEFAULT_ROWS, offset: int = 0,
) -> dict:
    rows = read_data(context, subject=subject, table=table, ticker=ticker, filters=filters)
    start = max(offset, 0)
    shown = rows[start:start + min(max(limit, 1), MAXIMUM_ROWS)]
    return {"table": table, "rows": shown, "row_count": len(rows), "truncated": start + len(shown) < len(rows)}


def read_data(
    context: ServiceContext, *, subject: str, table: str, ticker: str | None = None,
    filters: Mapping[str, object] | None = None,
) -> list[dict]:
    subject = ticker_symbol(subject)
    ticker = None if ticker is None else ticker_symbol(ticker)
    check_table(table)
    if not context.database_path(subject).exists():
        return []
    with closing(context.read_store(subject)) as store:
        return store.rows(table, ticker, **(filters or {}))


def read_statement_as_filed(
    context: ServiceContext, *, subject: str, ticker: str, statement: str, fiscal_year: int
) -> list[dict]:
    if statement not in STATEMENT_TABLES:
        raise ValueError(f"{statement} is not a statement; use one of {', '.join(STATEMENT_TABLES)}")
    subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    if not context.database_path(subject).exists():
        return []
    with closing(context.read_store(subject)) as store:
        annual_values = [
            row for table in STATEMENT_TABLES.values()
            for row in store.rows(table, ticker, fiscal_year=fiscal_year)
        ]
        rows = _annual_report_rows(store, ticker, statement, fiscal_year, annual_values)
        if not rows:
            return []
        parents = store.calculation_parents(ticker, rows[0]["accession"], statement)
    claims = {
        row["line_item"]: set(concepts(row["expression"]))
        for row in annual_values
        if row["statement"] == statement and row["status"] in FOUND_STATUSES and row["expression"]
    }
    return [
        {
            "position": row["position"],
            "depth": row["depth"],
            "label": row["label"],
            "concept": row["concept"],
            "is_total": bool(row["is_total"]),
            "negated": bool(row["negated"]),
            "value": row["value"],
            "assigned_to": _assigned_to(row["concept"], statement, claims, parents),
        }
        for row in rows
    ]


def _annual_report_rows(
    store: SqliteStore, ticker: str, statement: str, fiscal_year: int, annual_values: Sequence[dict]
) -> list[dict]:
    if not annual_values:
        return []
    period_end = annual_values[0]["period_end"]
    annual_reports = {row["accession"] for row in store.rows("filings", ticker, form=ANNUAL_REPORT_FORM)}
    longest_by_position: dict[int, dict] = {}
    for row in store.rows("filed_statement", ticker, fiscal_year=fiscal_year, statement=statement,
                          period_end=period_end):
        if row["accession"] not in annual_reports:
            continue
        kept = longest_by_position.get(row["position"])
        if kept is None or (row["period_start"] or period_end) < (kept["period_start"] or period_end):
            longest_by_position[row["position"]] = row
    return [longest_by_position[position] for position in sorted(longest_by_position)]


def _preference(line_item: str, claimed: set[str]) -> tuple:
    return len(claimed) > 1, REGISTRY_ORDER.index(line_item)


def _assigned_to(concept: str, statement: str, claims: dict[str, set[str]], parents: dict[str, str]) -> str | None:
    candidates = [item for item, claimed in claims.items() if concept in claimed]
    if not candidates and statement == BALANCE:
        ancestors = set(calculation_ancestors(parents, concept))
        candidates = [
            item for item, claimed in claims.items()
            if REGISTRY[item].balance_side is not None and claimed & ancestors
        ]
    if not candidates:
        return None
    return min(candidates, key=lambda item: _preference(item, claims[item]))
