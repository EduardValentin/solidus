from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass

from research_data.aggregate.claims import ANNUAL, assigned_line_item
from research_data.aggregate.filed_statements import (
    AnnualReportStatement,
    annual_report_statement,
    calculation_ancestors,
)
from research_data.domain.records import LineItemValue
from research_data.domain.tickers import ticker_symbol
from research_data.usecases.context import ServiceContext
from research_data.usecases.operations import DEFAULT_ROWS
from research_data.usecases.ports import StoreReader

STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
BALANCE = "balance"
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
    context.raw_tables.check_table(table)
    if not context.has_database(subject):
        return []
    return context.raw_tables.rows(subject, table, ticker, filters or {})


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
        annual_report = annual_report_of(store, StatementOfYear(ticker, statement, values))
        if annual_report is None:
            return []
        rows = annual_report.rows
        parents = store.calculation_parents(ticker, annual_report.accession, statement)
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
            "assigned_to": assigned_line_item(
                values, fiscal_year=fiscal_year, statement=statement, concept=row.concept,
                ancestors=calculation_ancestors(parents, row.concept) if statement == BALANCE else ()),
        }
        for row in rows
    ]


@dataclass(frozen=True)
class StatementOfYear:
    ticker: str
    statement: str
    annual_values: Sequence[LineItemValue]


def annual_report_of(store: StoreReader, wanted: StatementOfYear) -> AnnualReportStatement | None:
    if not wanted.annual_values:
        return None
    first = wanted.annual_values[0]
    by_accession = store.filed_rows_by_accession(wanted.ticker, wanted.statement, first.fiscal_year, first.period_end)
    return annual_report_statement(store.filings(wanted.ticker), by_accession)
