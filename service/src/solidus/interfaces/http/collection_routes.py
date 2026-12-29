from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, WithJsonSchema

from solidus.interfaces.wire.facade import descriptions
from solidus.interfaces.http.answers import answer, described, Result
from solidus.collection.ports.facade import CollectionOperations, DEFAULT_ROWS

COMPANY_PATH = "/companies/{ticker}"
PAGING_PARAMETERS = {"ticker", "limit", "offset"}

Company = Annotated[str, Path(description=descriptions.COMPANY)]


class MappingProposal(BaseModel):
    line_item: str = Field(description=descriptions.LINE_ITEM)
    expression: str = Field(description=descriptions.EXPRESSION)
    fiscal_year_from: int | None = Field(default=None, description=descriptions.FISCAL_YEAR_FROM)
    fiscal_year_to: int | None = Field(default=None, description=descriptions.FISCAL_YEAR_TO)
    company_only: bool = Field(default=True, description=descriptions.COMPANY_ONLY)


class GapResolution(BaseModel):
    line_item: str = Field(description=descriptions.LINE_ITEM)
    fiscal_year: int = Field(description=descriptions.FISCAL_YEAR)
    outcome: str = Field(description=descriptions.GAP_OUTCOME)
    document: str = Field(description=descriptions.DOCUMENT)
    passage: str = Field(description=descriptions.PASSAGE)
    number_as_written: str | None = Field(default=None, description=descriptions.NUMBER_AS_WRITTEN)
    scale: str | None = Field(default=None, description=descriptions.SCALE)
    scale_passage: str | None = Field(default=None, description=descriptions.SCALE_PASSAGE)


class NotReportedClaim(BaseModel):
    line_item: str = Field(description=descriptions.DECLARED_LINE_ITEM)
    fiscal_year_from: int | None = Field(default=None, description=descriptions.DECLARATION_YEAR_FROM)
    fiscal_year_to: int | None = Field(default=None, description=descriptions.DECLARATION_YEAR_TO)


class NoBreakdownClaim(BaseModel):
    name: str = Field(description=descriptions.DECLARED_BREAKDOWN_NAME)


class QuotedFigure(BaseModel):
    name: str = Field(description=descriptions.FIGURE_NAME)
    period: str = Field(description=descriptions.PERIOD)
    number_as_written: str = Field(description=descriptions.NUMBER_AS_WRITTEN)
    scale: str = Field(description=descriptions.SCALE)
    unit: str = Field(description=descriptions.UNIT)
    document: str = Field(description=descriptions.DOCUMENT)
    passage: str = Field(description=descriptions.PASSAGE)
    scale_passage: str | None = Field(default=None, description=descriptions.SCALE_PASSAGE)


class BreakdownProposal(BaseModel):
    name: str = Field(description=descriptions.BREAKDOWN_NAME)
    members: Annotated[Any, WithJsonSchema(descriptions.BREAKDOWN_MEMBERS_SCHEMA)] = Field(
        description=descriptions.BREAKDOWN_MEMBERS)
    fiscal_year_from: int | None = Field(default=None, description=descriptions.BREAKDOWN_YEAR_FROM)
    fiscal_year_to: int | None = Field(default=None, description=descriptions.BREAKDOWN_YEAR_TO)
    company_only: bool = Field(default=True, description=descriptions.COMPANY_ONLY)


class WebDocument(BaseModel):
    url: str = Field(description=descriptions.WEB_ADDRESS)
    name: str = Field(description=descriptions.WEB_DOCUMENT_NAME)


def build_router(operations: CollectionOperations) -> APIRouter:
    router = APIRouter()

    @router.post(f"{COMPANY_PATH}/collect", **described(descriptions.COLLECT_COMPANY))
    def collect_company(ticker: Company) -> Result:
        return answer("collect_company", lambda: operations.collect_company(ticker=ticker))

    @router.post(f"{COMPANY_PATH}/documents/collect", **described(descriptions.COLLECT_DOCUMENTS))
    def collect_documents(ticker: Company) -> Result:
        return answer("collect_documents", lambda: operations.collect_documents(ticker=ticker))

    @router.post(f"{COMPANY_PATH}/price/collect", **described(descriptions.COLLECT_PRICE))
    def collect_price(ticker: Company) -> Result:
        return answer("collect_price", lambda: operations.collect_price(ticker=ticker))

    @router.get(f"{COMPANY_PATH}/statements/{{statement}}/{{fiscal_year}}/as-filed",
                **described(descriptions.READ_STATEMENT_AS_FILED))
    def read_statement_as_filed(
        ticker: Company,
        statement: Annotated[str, Path(description=descriptions.STATEMENT)],
        fiscal_year: Annotated[int, Path(description=descriptions.FISCAL_YEAR)],
    ) -> Result:
        return answer("read_statement_as_filed", lambda: {"rows": operations.read_statement_as_filed(
            ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @router.get(f"{COMPANY_PATH}/gap-sources/{{group}}", **described(descriptions.READ_GAP_SOURCES))
    def read_gap_sources(
        ticker: Company,
        group: Annotated[str, Path(description=descriptions.GAP_GROUP)],
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_gap_sources", lambda: operations.read_gap_sources(ticker=ticker, group=group, offset=offset))

    @router.post(f"{COMPANY_PATH}/mappings", **described(descriptions.PROPOSE_MAPPING))
    def propose_mapping(ticker: Company, proposal: MappingProposal) -> Result:
        return answer("propose_mapping", lambda: operations.propose_mapping(
            ticker=ticker, **proposal.model_dump()))

    @router.post(f"{COMPANY_PATH}/gap-resolutions", **described(descriptions.RESOLVE_GAP))
    def resolve_gap(ticker: Company, resolution: GapResolution) -> Result:
        return answer("resolve_gap", lambda: operations.resolve_gap(ticker=ticker, **resolution.model_dump()))

    @router.post(f"{COMPANY_PATH}/not-reported", **described(descriptions.DECLARE_NOT_REPORTED))
    def declare_not_reported(ticker: Company, claim: NotReportedClaim) -> Result:
        return answer("declare_not_reported", lambda: operations.declare_not_reported(
            ticker=ticker, **claim.model_dump()))

    @router.post(f"{COMPANY_PATH}/no-breakdown", **described(descriptions.DECLARE_NO_BREAKDOWN))
    def declare_no_breakdown(ticker: Company, claim: NoBreakdownClaim) -> Result:
        return answer("declare_no_breakdown", lambda: operations.declare_no_breakdown(
            ticker=ticker, **claim.model_dump()))

    @router.post(f"{COMPANY_PATH}/text-figures", **described(descriptions.RECORD_TEXT_FIGURE))
    def record_text_figure(ticker: Company, figure: QuotedFigure) -> Result:
        return answer("record_text_figure", lambda: operations.record_text_figure(
            ticker=ticker, **figure.model_dump()))

    @router.get("/tables/{table}", summary=descriptions.READ_DATA.split("\n", 1)[0],
                description=f"{descriptions.READ_DATA}\n{descriptions.QUERY_FILTERS}")
    def read_data(
        request: Request,
        table: Annotated[str, Path(description=descriptions.TABLE)],
        ticker: Annotated[str | None, Query(description=descriptions.TICKER_FILTER)] = None,
        limit: Annotated[int, Query(description=descriptions.LIMIT)] = DEFAULT_ROWS,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        counts = Counter(name for name, _ in request.query_params.multi_items())
        repeated = [name for name, count in counts.items() if count > 1]
        if repeated:
            return JSONResponse({"error": f"{repeated[0]} is given more than once"}, status_code=400)
        filters = {name: value for name, value in request.query_params.items() if name not in PAGING_PARAMETERS}
        return answer("read_data", lambda: operations.read_data(
            table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

    @router.post(f"{COMPANY_PATH}/breakdowns", **described(descriptions.PROPOSE_BREAKDOWN))
    def propose_breakdown(ticker: Company, proposal: BreakdownProposal) -> Result:
        return answer("propose_breakdown", lambda: operations.propose_breakdown(
            ticker=ticker, **proposal.model_dump()))

    @router.get(f"{COMPANY_PATH}/report-tables/{{table}}", **described(descriptions.READ_TABLE))
    def read_table(
        ticker: Company,
        table: Annotated[str, Path(description=descriptions.REPORT_TABLE_PATH)],
        argument: Annotated[str | None, Query(description=descriptions.REPORT_TABLE_ARGUMENT)] = None,
    ) -> Result:
        spec = table if argument is None else f"{table} {argument}"
        return answer("read_table", lambda: operations.read_table(company=ticker, table=spec))

    @router.post(f"{COMPANY_PATH}/web-documents", **described(descriptions.SAVE_WEB_DOCUMENT))
    def save_web_document(ticker: Company, page: WebDocument) -> Result:
        return answer("save_web_document", lambda: operations.save_web_document(
            ticker=ticker, **page.model_dump()))

    return router
