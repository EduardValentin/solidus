from research_data.usecases import collect_company as company
from research_data.usecases import (
    breakdowns, declarations, documents, index, mappings, prices, projections, read, report_tables, text_figures,
    web_documents,
)
from research_data.usecases.context import ServiceContext


class ContextOperations:
    def __init__(self, context: ServiceContext) -> None:
        self._context = context

    def collect_company(self, *, subject: str, ticker: str) -> dict:
        return company.collect_company(self._context, subject=subject, ticker=ticker).to_dict()

    def collect_documents(self, *, subject: str, ticker: str) -> dict:
        return documents.collect_documents(self._context, subject=subject, ticker=ticker).to_dict()

    def collect_price(self, *, subject: str, ticker: str) -> dict:
        return prices.collect_price(self._context, subject=subject, ticker=ticker)

    def read_statement_as_filed(self, *, subject: str, ticker: str, statement: str, fiscal_year: int) -> list[dict]:
        return read.read_statement_as_filed(
            self._context, subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)

    def propose_mapping(
        self, *, subject: str, ticker: str, line_item: str, expression: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict:
        return mappings.propose_mapping(
            self._context, subject=subject, ticker=ticker, line_item=line_item, expression=expression,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict()

    def declare_not_reported(
        self, *, subject: str, ticker: str, line_item: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict:
        return declarations.declare_not_reported(
            self._context, subject=subject, ticker=ticker, line_item=line_item,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict()

    def record_text_figure(
        self, *, subject: str, ticker: str, name: str, period: str, number_as_written: str, scale: str,
        unit: str, document: str, passage: str, scale_passage: str | None,
    ) -> dict:
        return text_figures.record_text_figure(
            self._context, subject=subject, ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage)

    def read_data(
        self, *, subject: str, table: str, ticker: str | None, filters: dict | None, limit: int, offset: int,
    ) -> dict:
        return read.read_page(
            self._context, subject=subject, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset)

    def propose_breakdown(
        self, *, subject: str, ticker: str, name: str, members: object,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict:
        return breakdowns.propose_breakdown(
            self._context, subject=subject, ticker=ticker, name=name, members=members,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict()

    def compute_projections(self, *, subject: str, case: str, stage: str, assumptions: object) -> dict:
        return projections.compute_projections(
            self._context, subject=subject, case=case, stage=stage, assumptions=assumptions).to_dict()

    def read_table(self, *, subject: str, table: str) -> dict:
        return report_tables.read_table(self._context, subject=subject, table=table)

    def place_tables(self, *, subject: str, report: str) -> dict:
        return report_tables.place_tables(self._context, subject=subject, report=report)

    def check_report(self, *, subject: str, report: str) -> dict:
        return report_tables.check_report(self._context, subject=subject, report=report)

    def save_web_document(self, *, subject: str, ticker: str, url: str, name: str) -> dict:
        return web_documents.save_web_document(self._context, subject=subject, ticker=ticker, url=url, name=name)

    def update_index(self) -> dict:
        return index.update_index(self._context)
