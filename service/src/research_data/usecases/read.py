from collections.abc import Mapping, Sequence
from contextlib import closing
from datetime import date

from research_data.aggregate.annual import ANNUAL_REPORT_FORM
from research_data.aggregate.claims import Claim, claims_of
from research_data.aggregate.filed_statements import calculation_ancestors
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import LineItemValue
from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore, check_table
from research_data.usecases.context import ServiceContext

STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
VALUE_TABLES = (*STATEMENT_TABLES.values(), "quarters")
BALANCE = "balance"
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
    if not context.has_database(subject):
        return []
    with closing(context.read_store(subject)) as store, store.transaction():
        return store.rows(table, ticker, **(filters or {}))


def read_statement_as_filed(
    context: ServiceContext, *, subject: str, ticker: str, statement: str, fiscal_year: int
) -> list[dict]:
    if statement not in STATEMENT_TABLES:
        raise ValueError(f"{statement} is not a statement; use one of {', '.join(STATEMENT_TABLES)}")
    subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    if not context.has_database(subject):
        return []
    with closing(context.read_store(subject)) as store, store.transaction():
        annual_values = [
            row for table in STATEMENT_TABLES.values()
            for row in store.rows(table, ticker, fiscal_year=fiscal_year)
        ]
        rows = annual_report_rows(store, ticker, statement, fiscal_year, annual_values)
        if not rows:
            return []
        parents = store.calculation_parents(ticker, rows[0]["accession"], statement)
    values = [line_item_value(row) for row in annual_values]
    return [
        {
            "position": row["position"],
            "depth": row["depth"],
            "label": row["label"],
            "concept": row["concept"],
            "is_total": bool(row["is_total"]),
            "negated": bool(row["negated"]),
            "value": row["value"],
            "unit": row["unit"],
            "assigned_to": _assigned_to(values, row["concept"], statement, fiscal_year, parents),
        }
        for row in rows
    ]


def annual_report_rows(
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


def line_item_value(row: dict) -> LineItemValue:
    return LineItemValue(row["line_item"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"],
                         date.fromisoformat(row["period_end"]), row["value"], row["status"], row["expression"],
                         row["detail"])


def _preference(claim: Claim) -> tuple:
    return len(claim.concepts) > 1, REGISTRY_ORDER.index(claim.line_item)


def _assigned_to(
    values: Sequence[LineItemValue], concept: str, statement: str, fiscal_year: int, parents: dict[str, str]
) -> str | None:
    ancestors = calculation_ancestors(parents, concept) if statement == BALANCE else ()
    claims = claims_of(values, fiscal_year=fiscal_year, statement=statement, concept=concept, ancestors=ancestors)
    candidates = [claim for claim in claims if claim.direct] or [claim for claim in claims if claim.on_balance_side]
    if not candidates:
        return None
    return min(candidates, key=_preference).line_item
