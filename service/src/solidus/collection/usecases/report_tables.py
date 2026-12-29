from collections.abc import Sequence
from contextlib import closing, suppress

from solidus.figures.facade import ANNUAL
from solidus.kernel.facade import CollectedCompany, CompanyData, FiledRow, REGISTRY, ReportData, ticker_symbol
from solidus.collection.ports.facade import STATEMENT_TABLES, StoreReader
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.read import annual_report_of, StatementOfYear


def read_table(context: ServiceContext, *, company: str, table: str) -> dict:
    data = _read_report_data(context, company)
    return {"table": table, "markdown": context.renderer.render(table, data)}


def table_data_of(context: ServiceContext, company: str, spec: str) -> dict:
    return context.renderer.data(spec, _read_report_data(context, company))


def tables_data_of(context: ServiceContext, company: str, specs: Sequence[str]) -> dict[str, dict]:
    """Several tables from one read of the company, without those that cannot be built."""
    data = _read_report_data(context, company)
    tables = {}
    for spec in specs:
        with suppress(ValueError):
            tables[spec] = context.renderer.data(spec, data)
    return tables


def _read_report_data(context: ServiceContext, company: str) -> ReportData:
    company = ticker_symbol(company)
    with closing(context.read_store()) as store, store.transaction():
        return report_data(store, company)


def report_data(store: StoreReader, company: str) -> ReportData:
    collected = {each.company.ticker: each for each in store.companies()}
    if company not in collected:
        raise ValueError(f"{company} has not been collected")
    peers = [collected[peer] for peer in store.peers(company) if peer in collected]
    return ReportData(
        company=_company(store, collected[company], labelled=True),
        peers=[_company(store, each, labelled=False) for each in peers],
        presented=_presented(store, company),
        breakdown_figures=store.breakdown_figures(company),
        stored_breakdowns=frozenset(breakdown.name for breakdown in store.breakdowns(company)),
        insider_transactions=store.insider_transactions(company),
        undisclosed_breakdowns=store.no_breakdown_declarations(company),
    )


def _company(store: StoreReader, collected: CollectedCompany, *, labelled: bool) -> CompanyData:
    ticker = collected.company.ticker
    return CompanyData(
        ticker, collected.company.name, store.line_item_values(ticker), store.metrics(ticker),
        store.labels(ticker) if labelled else {}, store.year_end_changes(ticker),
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
