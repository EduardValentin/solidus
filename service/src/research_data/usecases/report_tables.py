from contextlib import closing

from research_data.aggregate.claims import ANNUAL
from research_data.reports.tables.catalogue import PROJECTION_CASE_TABLE, QUARTER_TABLE, TABLE_NAMES, ReportData, build_table
from research_data.reports.tables.company import CompanyData
from research_data.reports.tables.model import render
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import CollectedCompany, FiledRow
from research_data.domain.tickers import ticker_symbol
from research_data.usecases.ports import StoreReader
from research_data.usecases.context import SUBJECT_ROLE, ServiceContext
from research_data.usecases.read import STATEMENT_TABLES, StatementOfYear, annual_report_of


def read_table(context: ServiceContext, *, subject: str, table: str) -> dict:
    subject = ticker_symbol(subject)
    if not context.has_collected(subject):
        raise ValueError(f"{subject} has not been collected")
    with closing(context.read_store(subject)) as store, store.transaction():
        data = report_data(store, subject)
    return {"table": table, "markdown": render(build_table(table, data))}


def report_data(store: StoreReader, subject: str) -> ReportData:
    companies = store.companies()
    subject_company = next((each for each in companies if each.role == SUBJECT_ROLE), None)
    if subject_company is None:
        raise ValueError(f"{subject} has not been collected")
    peers = sorted((each for each in companies if each.role != SUBJECT_ROLE), key=lambda each: each.company.ticker)
    return ReportData(
        subject=_company(store, subject_company, labelled=True),
        peers=[_company(store, each, labelled=False) for each in peers],
        presented=_presented(store, subject_company.company.ticker),
        breakdown_figures=store.breakdown_figures(subject),
        stored_breakdowns=frozenset(breakdown.name for breakdown in store.breakdowns(subject)),
        insider_transactions=store.insider_transactions(subject),
        projections=store.projection_cases(subject_company.company.ticker),
    )


def _company(store: StoreReader, collected: CollectedCompany, *, labelled: bool) -> CompanyData:
    ticker = collected.company.ticker
    return CompanyData(
        ticker, collected.company.name, store.line_item_values(ticker), store.metrics(ticker),
        store.labels(ticker) if labelled else {},
    )


def _presented(store: StoreReader, ticker: str) -> dict[str, list[FiledRow]]:
    presented: dict[str, list[FiledRow]] = {}
    values = [value for value in store.line_item_values(ticker) if value.period_type == ANNUAL]
    for statement in STATEMENT_TABLES:
        annual_values = [value for value in values if REGISTRY[value.line_item].statement == statement]
        if not annual_values:
            continue
        latest = max(value.fiscal_year for value in annual_values)
        latest_values = [value for value in annual_values if value.fiscal_year == latest]
        annual_report = annual_report_of(store, StatementOfYear(ticker, statement, latest_values))
        if annual_report is not None:
            presented[statement] = store.filed_rows(ticker, annual_report.accession, statement)
    return presented
