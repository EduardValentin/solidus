from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass

from solidus.figures.facade import (
    ANNUAL,
    annual_report_statement,
    AnnualReportStatement,
    assigned_line_item,
    calculation_ancestors,
)
from solidus.kernel.facade import LineItemValue, ticker_symbol
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.ports.facade import DEFAULT_ROWS, MAXIMUM_ROWS, STATEMENT_TABLES, StoreReader

BALANCE = "balance"


def read_page(
    context: ServiceContext, *, table: str, ticker: str | None = None,
    filters: Mapping[str, object] | None = None, limit: int = DEFAULT_ROWS, offset: int = 0,
) -> dict:
    rows = read_data(context, table=table, ticker=ticker, filters=filters)
    start = max(offset, 0)
    shown = rows[start:start + min(max(limit, 1), MAXIMUM_ROWS)]
    return {"table": table, "rows": shown, "row_count": len(rows), "truncated": start + len(shown) < len(rows)}


def read_data(
    context: ServiceContext, *, table: str, ticker: str | None = None,
    filters: Mapping[str, object] | None = None,
) -> list[dict]:
    ticker = None if ticker is None else ticker_symbol(ticker)
    context.raw_tables.check_table(table)
    return context.raw_tables.rows(table, ticker, filters or {})


def read_statement_as_filed(
    context: ServiceContext, *, ticker: str, statement: str, fiscal_year: int
) -> list[dict]:
    if statement not in STATEMENT_TABLES:
        raise ValueError(f"{statement} is not a statement; use one of {', '.join(STATEMENT_TABLES)}")
    ticker = ticker_symbol(ticker)
    with closing(context.read_store()) as store, store.transaction():
        values = [value for value in store.line_item_values(ticker, fiscal_year) if value.period_type == ANNUAL]
        return statement_rows(store, StatementOfYear(ticker, statement, values))


def statement_rows(store: StoreReader, wanted: "StatementOfYear") -> list[dict]:
    annual_report = annual_report_of(store, wanted)
    if annual_report is None:
        return []
    statement, values = wanted.statement, wanted.annual_values
    fiscal_year = values[0].fiscal_year
    rows = annual_report.rows
    parents = store.calculation_parents(wanted.ticker, annual_report.accession, statement)
    return [
        {
            "position": row.position,
            "depth": row.depth,
            "label": row.label,
            "concept": row.concept,
            "is_total": row.is_total,
            "negated": row.negated,
            "presented_value": row.presented_value,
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
