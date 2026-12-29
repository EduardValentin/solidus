from solidus.collection.usecases import (
    breakdowns,
    collect_company as company,
    declarations,
    documents,
    gap_sources,
    mappings,
    no_breakdown,
    prices,
    read,
    report_tables,
    resolve_gap,
    text_figures,
    web_documents,
)
from solidus.collection.usecases.context import ServiceContext

class ContextOperations:
    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    def collect_company(self, *, ticker: str) -> dict:
        return company.collect_company(self._context, ticker=ticker).to_dict()

    def collect_documents(self, *, ticker: str) -> dict:
        return documents.collect_documents(self._context, ticker=ticker).to_dict()

    def collect_price(self, *, ticker: str) -> dict:
        return prices.collect_price(self._context, ticker=ticker)

    def read_statement_as_filed(self, *, ticker: str, statement: str, fiscal_year: int) -> list[dict]:
        return read.read_statement_as_filed(
            self._context, ticker=ticker, statement=statement, fiscal_year=fiscal_year)

    def read_gap_sources(self, *, ticker: str, group: str, offset: int) -> dict:
        return gap_sources.read_gap_sources(self._context, ticker=ticker, group=group, offset=offset)

    def propose_mapping(
        self, *, ticker: str, line_item: str, expression: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None, company_only: bool = True,
    ) -> dict:
        return mappings.propose_mapping(
            self._context, ticker=ticker, line_item=line_item, expression=expression,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only).to_dict()

    def resolve_gap(
        self, *, ticker: str, line_item: str, fiscal_year: int, outcome: str, document: str,
        passage: str, number_as_written: str | None, scale: str | None, scale_passage: str | None,
    ) -> dict:
        return resolve_gap.resolve_gap(
            self._context, ticker=ticker, line_item=line_item, fiscal_year=fiscal_year, outcome=outcome,
            document=document, passage=passage, number_as_written=number_as_written, scale=scale,
            scale_passage=scale_passage)

    def declare_not_reported(
        self, *, ticker: str, line_item: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict:
        return declarations.declare_not_reported(
            self._context, ticker=ticker, line_item=line_item,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict()

    def declare_no_breakdown(self, *, ticker: str, name: str) -> dict:
        return no_breakdown.declare_no_breakdown(self._context, ticker=ticker, name=name).to_dict()

    def record_text_figure(
        self, *, ticker: str, name: str, period: str, number_as_written: str, scale: str,
        unit: str, document: str, passage: str, scale_passage: str | None,
    ) -> dict:
        return text_figures.record_text_figure(
            self._context, ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage)

    def read_data(
        self, *, table: str, ticker: str | None, filters: dict | None, limit: int, offset: int,
    ) -> dict:
        return read.read_page(
            self._context, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset)

    def propose_breakdown(
        self, *, ticker: str, name: str, members: object,
        fiscal_year_from: int | None, fiscal_year_to: int | None, company_only: bool = True,
    ) -> dict:
        return breakdowns.propose_breakdown(
            self._context, ticker=ticker, name=name, members=members,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only).to_dict()

    def read_table(self, *, company: str, table: str) -> dict:
        return report_tables.read_table(self._context, company=company, table=table)

    def save_web_document(self, *, ticker: str, url: str, name: str) -> dict:
        return web_documents.save_web_document(self._context, ticker=ticker, url=url, name=name)
