from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field, WithJsonSchema

from solidus.interfaces.wire.facade import descriptions
from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate, writes
from solidus.collection.ports.facade import CollectionOperations, DEFAULT_ROWS

Company = Annotated[str, Field(description=descriptions.COMPANY)]
FiscalYear = Annotated[int, Field(description=descriptions.FISCAL_YEAR)]


def register(server: MCPServer, operations: CollectionOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.COLLECT_COMPANY, scope=writes("ticker"))
    def collect_company(ticker: Company) -> Result:
        return answer("collect_company", lambda: operations.collect_company(
            ticker=ticker))

    @described(descriptions.COLLECT_DOCUMENTS, scope=writes("ticker"))
    def collect_documents(ticker: Company) -> Result:
        return answer("collect_documents", lambda: operations.collect_documents(ticker=ticker))

    @described(descriptions.COLLECT_PRICE, scope=writes("ticker"))
    def collect_price(ticker: Company) -> Result:
        return answer("collect_price", lambda: operations.collect_price(ticker=ticker))

    @described(descriptions.READ_STATEMENT_AS_FILED, scope=READS)
    def read_statement_as_filed(
        ticker: Company,
        statement: Annotated[str, Field(description=descriptions.STATEMENT)],
        fiscal_year: FiscalYear,
    ) -> Result:
        return answer("read_statement_as_filed", lambda: {"rows": operations.read_statement_as_filed(
            ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @described(descriptions.READ_GAP_SOURCES, scope=READS)
    def read_gap_sources(
        ticker: Company,
        group: Annotated[str, Field(description=descriptions.GAP_GROUP)],
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_gap_sources", lambda: operations.read_gap_sources(ticker=ticker, group=group, offset=offset))

    @described(descriptions.PROPOSE_MAPPING, scope=writes("ticker"))
    def propose_mapping(
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.LINE_ITEM)],
        expression: Annotated[str, Field(description=descriptions.EXPRESSION)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.FISCAL_YEAR_TO)] = None,
        company_only: Annotated[bool, Field(description=descriptions.COMPANY_ONLY)] = True,
    ) -> Result:
        return answer("propose_mapping", lambda: operations.propose_mapping(
            ticker=ticker, line_item=line_item, expression=expression,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only))

    @described(descriptions.RESOLVE_GAP, scope=writes("ticker"))
    def resolve_gap(
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.LINE_ITEM)],
        fiscal_year: FiscalYear,
        outcome: Annotated[str, Field(description=descriptions.GAP_OUTCOME)],
        document: Annotated[str, Field(description=descriptions.DOCUMENT)],
        passage: Annotated[str, Field(description=descriptions.PASSAGE)],
        number_as_written: Annotated[str | None, Field(description=descriptions.NUMBER_AS_WRITTEN)] = None,
        scale: Annotated[str | None, Field(description=descriptions.SCALE)] = None,
        scale_passage: Annotated[str | None, Field(description=descriptions.SCALE_PASSAGE)] = None,
    ) -> Result:
        return answer("resolve_gap", lambda: operations.resolve_gap(
            ticker=ticker, line_item=line_item, fiscal_year=fiscal_year, outcome=outcome, document=document,
            passage=passage, number_as_written=number_as_written, scale=scale, scale_passage=scale_passage))

    @described(descriptions.DECLARE_NOT_REPORTED, scope=writes("ticker"))
    def declare_not_reported(
        ticker: Company,
        line_item: Annotated[str, Field(description=descriptions.DECLARED_LINE_ITEM)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.DECLARATION_YEAR_TO)] = None,
    ) -> Result:
        return answer("declare_not_reported", lambda: operations.declare_not_reported(
            ticker=ticker, line_item=line_item,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to))

    @described(descriptions.DECLARE_NO_BREAKDOWN, scope=writes("ticker"))
    def declare_no_breakdown(
        ticker: Company,
        name: Annotated[str, Field(description=descriptions.DECLARED_BREAKDOWN_NAME)],
    ) -> Result:
        return answer("declare_no_breakdown", lambda: operations.declare_no_breakdown(ticker=ticker, name=name))

    @described(descriptions.RECORD_TEXT_FIGURE, scope=writes("ticker"))
    def record_text_figure(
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
        return answer("record_text_figure", lambda: operations.record_text_figure(
            ticker=ticker, name=name, period=period,
            number_as_written=number_as_written, scale=scale, unit=unit, document=document, passage=passage,
            scale_passage=scale_passage))

    @described(descriptions.READ_DATA, scope=READS)
    def read_data(
        table: Annotated[str, Field(description=descriptions.TABLE)],
        ticker: Annotated[str | None, Field(description=descriptions.TICKER_FILTER)] = None,
        filters: Annotated[dict[str, str | int | float | None] | None, Field(description=descriptions.FILTERS)] = None,
        limit: Annotated[int, Field(description=descriptions.LIMIT)] = DEFAULT_ROWS,
        offset: Annotated[int, Field(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_data", lambda: operations.read_data(
            table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

    @described(descriptions.PROPOSE_BREAKDOWN, scope=writes("ticker"))
    def propose_breakdown(
        ticker: Company,
        name: Annotated[str, Field(description=descriptions.BREAKDOWN_NAME)],
        members: Annotated[Any, WithJsonSchema(descriptions.BREAKDOWN_MEMBERS_SCHEMA),
                           Field(description=descriptions.BREAKDOWN_MEMBERS)],
        fiscal_year_from: Annotated[int | None, Field(description=descriptions.BREAKDOWN_YEAR_FROM)] = None,
        fiscal_year_to: Annotated[int | None, Field(description=descriptions.BREAKDOWN_YEAR_TO)] = None,
        company_only: Annotated[bool, Field(description=descriptions.COMPANY_ONLY)] = True,
    ) -> Result:
        return answer("propose_breakdown", lambda: operations.propose_breakdown(
            ticker=ticker, name=name, members=members,
            fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only))

    @described(descriptions.READ_TABLE, scope=READS)
    def read_table(company: Company, table: Annotated[str, Field(description=descriptions.REPORT_TABLE)]) -> Result:
        return answer("read_table", lambda: operations.read_table(company=company, table=table))

    @described(descriptions.SAVE_WEB_DOCUMENT, scope=writes("ticker"))
    def save_web_document(
        ticker: Company,
        url: Annotated[str, Field(description=descriptions.WEB_ADDRESS)],
        name: Annotated[str, Field(description=descriptions.WEB_DOCUMENT_NAME)],
    ) -> Result:
        return answer("save_web_document", lambda: operations.save_web_document(
            ticker=ticker, url=url, name=name))
