import logging
import sys
from collections.abc import Callable
from contextlib import redirect_stdout
from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from research_data.interfaces import descriptions
from research_data.interfaces.serial import use_case_lock
from research_data.store.sqlite_store import DatabaseBusy, SchemaMismatch
from research_data.usecases import collect_company as company
from research_data.usecases import (
    breakdowns, declarations, documents, index, mappings, prices, read, report_tables, text_figures, web_documents,
)
from research_data.usecases.context import ServiceContext

logger = logging.getLogger(__name__)

SERVER_NAME = "research-data"

Result = dict[str, Any]

Subject = Annotated[str, Field(description=descriptions.SUBJECT)]
Company = Annotated[str, Field(description=descriptions.COMPANY)]
FiscalYear = Annotated[int, Field(description=descriptions.FISCAL_YEAR)]
Report = Annotated[str, Field(description=descriptions.REPORT)]


def build_server(context: ServiceContext) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)

    def register(description: str) -> Callable[[Callable[..., Result]], Callable[..., Result]]:
        def add(tool: Callable[..., Result]) -> Callable[..., Result]:
            server.add_tool(tool, description=description)
            return tool

        return add

    @register(descriptions.COLLECT_COMPANY)
    def collect_company(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_company", lambda: company.collect_company(
            context, subject=subject, ticker=ticker).to_dict())

    @register(descriptions.COLLECT_DOCUMENTS)
    def collect_documents(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_documents", lambda: documents.collect_documents(
            context, subject=subject, ticker=ticker).to_dict())

    @register(descriptions.COLLECT_PRICE)
    def collect_price(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_price", lambda: prices.collect_price(context, subject=subject, ticker=ticker))

    @register(descriptions.READ_STATEMENT_AS_FILED)
    def read_statement_as_filed(
        subject: Subject,
        ticker: Company,
        statement: Annotated[str, Field(description=descriptions.STATEMENT)],
        fiscal_year: FiscalYear,
    ) -> Result:
        return _answer("read_statement_as_filed", lambda: {"rows": read.read_statement_as_filed(
            context, subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @register(descriptions.PROPOSE_MAPPING)
    def propose_mapping(
        subject: Subject,
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.LINE_ITEM)],
        expression: Annotated[str, Field(description=descriptions.EXPRESSION)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_TO)] = None,
    ) -> Result:
        return _answer("propose_mapping", lambda: mappings.propose_mapping(
            context, subject=subject, ticker=ticker, line_item=line_item, expression=expression,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict())

    @register(descriptions.DECLARE_NOT_REPORTED)
    def declare_not_reported(
        subject: Subject,
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.DECLARED_LINE_ITEM)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_TO)] = None,
    ) -> Result:
        return _answer("declare_not_reported", lambda: declarations.declare_not_reported(
            context, subject=subject, ticker=ticker, line_item=line_item,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict())

    @register(descriptions.RECORD_TEXT_FIGURE)
    def record_text_figure(
        subject: Subject,
        ticker: Company,
        name: Annotated[str, Field(description=descriptions.FIGURE_NAME)],
        period: Annotated[str, Field(description=descriptions.PERIOD)],
        number_as_written: Annotated[str, Field(description=descriptions.NUMBER_AS_WRITTEN)],
        scale: Annotated[str, Field(description=descriptions.SCALE)],
        unit: Annotated[str, Field(description=descriptions.UNIT)],
        document: Annotated[str, Field(description=descriptions.DOCUMENT)],
        passage: Annotated[str, Field(description=descriptions.PASSAGE)],
        scale_passage: Annotated[str | None, Field(description=descriptions.SCALE_PASSAGE)] = None,
    ) -> Result:
        return _answer("record_text_figure", lambda: text_figures.record_text_figure(
            context, subject=subject, ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage))

    @register(descriptions.READ_DATA)
    def read_data(
        subject: Subject,
        table: Annotated[str, Field(description=descriptions.TABLE)],
        ticker: Annotated[str | None, Field(description=descriptions.TICKER_FILTER)] = None,
        filters: Annotated[dict[str, str | int | float | None] | None, Field(description=descriptions.FILTERS)] = None,
        limit: Annotated[int, Field(description=descriptions.LIMIT)] = read.DEFAULT_ROWS,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return _answer("read_data", lambda: read.read_page(
            context, subject=subject, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

    @register(descriptions.PROPOSE_BREAKDOWN)
    def propose_breakdown(
        subject: Subject,
        ticker: Company,
        name: Annotated[str, Field(description=descriptions.BREAKDOWN_NAME)],
        members: Annotated[Any, WithJsonSchema(descriptions.BREAKDOWN_MEMBERS_SCHEMA),
                           Field(description=descriptions.BREAKDOWN_MEMBERS)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.BREAKDOWN_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.BREAKDOWN_YEAR_TO)] = None,
    ) -> Result:
        return _answer("propose_breakdown", lambda: breakdowns.propose_breakdown(
            context, subject=subject, ticker=ticker, name=name, members=members,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to).to_dict())

    @register(descriptions.READ_TABLE)
    def read_table(subject: Subject, table: Annotated[str, Field(description=descriptions.REPORT_TABLE)]) -> Result:
        return _answer("read_table", lambda: report_tables.read_table(context, subject=subject, table=table))

    @register(descriptions.PLACE_TABLES)
    def place_tables(subject: Subject, report: Report) -> Result:
        return _answer("place_tables", lambda: report_tables.place_tables(context, subject=subject, report=report))

    @register(descriptions.CHECK_REPORT)
    def check_report(subject: Subject, report: Report) -> Result:
        return _answer("check_report", lambda: report_tables.check_report(context, subject=subject, report=report))

    @register(descriptions.SAVE_WEB_DOCUMENT)
    def save_web_document(
        subject: Subject,
        ticker: Company,
        url: Annotated[str, Field(description=descriptions.WEB_ADDRESS)],
        name: Annotated[str, Field(description=descriptions.WEB_DOCUMENT_NAME)],
    ) -> Result:
        return _answer("save_web_document", lambda: web_documents.save_web_document(
            context, subject=subject, ticker=ticker, url=url, name=name))

    @register(descriptions.UPDATE_INDEX)
    def update_index() -> Result:
        return _answer("update_index", lambda: index.update_index(context))

    return server


def _answer(tool: str, call: Callable[[], Result]) -> Result:
    try:
        with use_case_lock, redirect_stdout(sys.stderr):
            return call()
    except (ValueError, SchemaMismatch, DatabaseBusy) as error:
        return {"error": str(error)}
    except Exception as error:
        logger.exception("the %s tool failed", tool)
        return {"error": f"internal error: {type(error).__name__}: {error}"}
