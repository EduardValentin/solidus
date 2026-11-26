from collections.abc import Mapping, Sequence
from contextlib import closing

from research_data.aggregate.claims import ANNUAL, Claim, claims_of
from research_data.aggregate.filed_statements import annual_report_statement, calculation_ancestors
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import FiledRow, LineItemValue
from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore, check_table
from research_data.usecases.context import ServiceContext

STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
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
        values = [value for value in store.line_item_values(ticker, fiscal_year) if value.period_type == ANNUAL]
        annual_report = annual_report_of(store, ticker, statement, values)
        if annual_report is None:
            return []
        accession, rows = annual_report
        parents = store.calculation_parents(ticker, accession, statement)
    return [
        {
            "position": row.position,
            "depth": row.depth,
            "label": row.label,
            "concept": row.concept,
            "is_total": row.is_total,
            "negated": row.negated,
            "value": row.value,
            "unit": row.unit,
            "assigned_to": _assigned_to(values, row.concept, statement, fiscal_year, parents),
        }
        for row in rows
    ]


def annual_report_of(
    store: SqliteStore, ticker: str, statement: str, annual_values: Sequence[LineItemValue]
) -> tuple[str, list[FiledRow]] | None:
    if not annual_values:
        return None
    first = annual_values[0]
    by_accession = store.filed_rows_by_accession(ticker, statement, first.fiscal_year, first.period_end)
    return annual_report_statement(store.filings(ticker), by_accession)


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
