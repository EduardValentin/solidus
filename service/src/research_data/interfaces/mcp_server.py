import logging
import sys
from collections.abc import Callable
from contextlib import redirect_stdout
from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from research_data.interfaces import descriptions
from research_data.interfaces.serial import use_case_lock
from research_data.usecases.operations import DEFAULT_ROWS, CollectionOperations
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch

logger = logging.getLogger(__name__)

SERVER_NAME = "research-data"

Result = dict[str, Any]

Subject = Annotated[str, Field(description=descriptions.SUBJECT)]
Company = Annotated[str, Field(description=descriptions.COMPANY)]
FiscalYear = Annotated[int, Field(description=descriptions.FISCAL_YEAR)]
Report = Annotated[str, Field(description=descriptions.REPORT)]


def build_server(operations: CollectionOperations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)

    def register(description: str) -> Callable[[Callable[..., Result]], Callable[..., Result]]:
        def add(tool: Callable[..., Result]) -> Callable[..., Result]:
            server.add_tool(tool, description=description)
            return tool

        return add

    @register(descriptions.COLLECT_COMPANY)
    def collect_company(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_company", lambda: operations.collect_company(
            subject=subject, ticker=ticker))

    @register(descriptions.COLLECT_DOCUMENTS)
    def collect_documents(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_documents", lambda: operations.collect_documents(subject=subject, ticker=ticker))

    @register(descriptions.COLLECT_PRICE)
    def collect_price(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_price", lambda: operations.collect_price(subject=subject, ticker=ticker))

    @register(descriptions.READ_STATEMENT_AS_FILED)
    def read_statement_as_filed(
        subject: Subject,
        ticker: Company,
        statement: Annotated[str, Field(description=descriptions.STATEMENT)],
        fiscal_year: FiscalYear,
    ) -> Result:
        return _answer("read_statement_as_filed", lambda: {"rows": operations.read_statement_as_filed(
            subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @register(descriptions.PROPOSE_MAPPING)
    def propose_mapping(
        subject: Subject,
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.LINE_ITEM)],
        expression: Annotated[str, Field(description=descriptions.EXPRESSION)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_TO)] = None,
    ) -> Result:
        return _answer("propose_mapping", lambda: operations.propose_mapping(
            subject=subject, ticker=ticker, line_item=line_item, expression=expression,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to))

    @register(descriptions.DECLARE_NOT_REPORTED)
    def declare_not_reported(
        subject: Subject,
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.DECLARED_LINE_ITEM)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_TO)] = None,
    ) -> Result:
        return _answer("declare_not_reported", lambda: operations.declare_not_reported(
            subject=subject, ticker=ticker, line_item=line_item,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to))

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
        return _answer("record_text_figure", lambda: operations.record_text_figure(
            subject=subject, ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage))

    @register(descriptions.READ_DATA)
    def read_data(
        subject: Subject,
        table: Annotated[str, Field(description=descriptions.TABLE)],
        ticker: Annotated[str | None, Field(description=descriptions.TICKER_FILTER)] = None,
        filters: Annotated[dict[str, str | int | float | None] | None, Field(description=descriptions.FILTERS)] = None,
        limit: Annotated[int, Field(description=descriptions.LIMIT)] = DEFAULT_ROWS,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return _answer("read_data", lambda: operations.read_data(
            subject=subject, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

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
        return _answer("propose_breakdown", lambda: operations.propose_breakdown(
            subject=subject, ticker=ticker, name=name, members=members,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to))

    @register(descriptions.COMPUTE_PROJECTIONS)
    def compute_projections(
        subject: Subject,
        case: Annotated[str, Field(description=descriptions.PROJECTION_CASE)],
        stage: Annotated[str, Field(description=descriptions.PROJECTION_STAGE)],
        assumptions: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_ASSUMPTIONS_SCHEMA),
                               Field(description=descriptions.PROJECTION_ASSUMPTIONS)],
    ) -> Result:
        return _answer("compute_projections", lambda: operations.compute_projections(
            subject=subject, case=case, stage=stage, assumptions=assumptions))

    @register(descriptions.READ_TABLE)
    def read_table(subject: Subject, table: Annotated[str, Field(description=descriptions.REPORT_TABLE)]) -> Result:
        return _answer("read_table", lambda: operations.read_table(subject=subject, table=table))

    @register(descriptions.PLACE_TABLES)
    def place_tables(subject: Subject, report: Report) -> Result:
        return _answer("place_tables", lambda: operations.place_tables(subject=subject, report=report))

    @register(descriptions.CHECK_REPORT)
    def check_report(subject: Subject, report: Report) -> Result:
        return _answer("check_report", lambda: operations.check_report(subject=subject, report=report))

    @register(descriptions.SAVE_WEB_DOCUMENT)
    def save_web_document(
        subject: Subject,
        ticker: Company,
        url: Annotated[str, Field(description=descriptions.WEB_ADDRESS)],
        name: Annotated[str, Field(description=descriptions.WEB_DOCUMENT_NAME)],
    ) -> Result:
        return _answer("save_web_document", lambda: operations.save_web_document(
            subject=subject, ticker=ticker, url=url, name=name))

    @register(descriptions.UPDATE_INDEX)
    def update_index() -> Result:
        return _answer("update_index", lambda: operations.update_index())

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
