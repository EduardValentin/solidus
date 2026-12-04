from collections import Counter
from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, WithJsonSchema

from research_data.interfaces import descriptions
from research_data.interfaces.http.answers import Result, answer, read
from research_data.usecases.operations import DEFAULT_ROWS, CollectionOperations

COMPANY_PATH = "/companies/{ticker}"
PAGING_PARAMETERS = {"ticker", "limit", "offset"}

Company = Annotated[str, Path(description=descriptions.COMPANY)]


class MappingProposal(BaseModel):
    line_item: str = Field(description=descriptions.LINE_ITEM)
    expression: str = Field(description=descriptions.EXPRESSION)
    fiscal_year_from: int | None = Field(default=None, description=descriptions.FISCAL_YEAR_FROM)
    fiscal_year_to: int | None = Field(default=None, description=descriptions.FISCAL_YEAR_TO)


class NotReportedClaim(BaseModel):
    line_item: str = Field(description=descriptions.DECLARED_LINE_ITEM)
    fiscal_year_from: int | None = Field(default=None, description=descriptions.DECLARATION_YEAR_FROM)
    fiscal_year_to: int | None = Field(default=None, description=descriptions.DECLARATION_YEAR_TO)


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


class ProjectionProposal(BaseModel):
    stage: str = Field(description=descriptions.PROJECTION_STAGE)
    assumptions: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_ASSUMPTIONS_SCHEMA)] = Field(
        description=descriptions.PROJECTION_ASSUMPTIONS)


class WebDocument(BaseModel):
    url: str = Field(description=descriptions.WEB_ADDRESS)
    name: str = Field(description=descriptions.WEB_DOCUMENT_NAME)


def _described(description: str) -> dict[str, str]:
    return {"summary": description.split("\n", 1)[0], "description": description}


def build_router(operations: CollectionOperations) -> APIRouter:
    router = APIRouter()

    @router.post(f"{COMPANY_PATH}/collect", **_described(descriptions.COLLECT_COMPANY))
    def collect_company(ticker: Company) -> Result:
        return answer("collect_company", lambda: operations.collect_company(ticker=ticker))

    @router.post(f"{COMPANY_PATH}/documents/collect", **_described(descriptions.COLLECT_DOCUMENTS))
    def collect_documents(ticker: Company) -> Result:
        return answer("collect_documents", lambda: operations.collect_documents(ticker=ticker))

    @router.post(f"{COMPANY_PATH}/price/collect", **_described(descriptions.COLLECT_PRICE))
    def collect_price(ticker: Company) -> Result:
        return answer("collect_price", lambda: operations.collect_price(ticker=ticker))

    @router.get(f"{COMPANY_PATH}/statements/{{statement}}/{{fiscal_year}}/as-filed",
                **_described(descriptions.READ_STATEMENT_AS_FILED))
    def read_statement_as_filed(
        ticker: Company,
        statement: Annotated[str, Path(description=descriptions.STATEMENT)],
        fiscal_year: Annotated[int, Path(description=descriptions.FISCAL_YEAR)],
    ) -> Result:
        return read("read_statement_as_filed", lambda: {"rows": operations.read_statement_as_filed(
            ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @router.post(f"{COMPANY_PATH}/mappings", **_described(descriptions.PROPOSE_MAPPING))
    def propose_mapping(ticker: Company, proposal: MappingProposal) -> Result:
        return answer("propose_mapping", lambda: operations.propose_mapping(
            ticker=ticker, **proposal.model_dump()))

    @router.post(f"{COMPANY_PATH}/not-reported", **_described(descriptions.DECLARE_NOT_REPORTED))
    def declare_not_reported(ticker: Company, claim: NotReportedClaim) -> Result:
        return answer("declare_not_reported", lambda: operations.declare_not_reported(
            ticker=ticker, **claim.model_dump()))

    @router.post(f"{COMPANY_PATH}/text-figures", **_described(descriptions.RECORD_TEXT_FIGURE))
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
        return read("read_data", lambda: operations.read_data(
            table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

    @router.post(f"{COMPANY_PATH}/breakdowns", **_described(descriptions.PROPOSE_BREAKDOWN))
    def propose_breakdown(ticker: Company, proposal: BreakdownProposal) -> Result:
        return answer("propose_breakdown", lambda: operations.propose_breakdown(
            ticker=ticker, **proposal.model_dump()))

    @router.put(f"{COMPANY_PATH}/projections/{{case}}", **_described(descriptions.COMPUTE_PROJECTIONS))
    def compute_projections(
        ticker: Company,
        case: Annotated[str, Path(description=descriptions.PROJECTION_CASE)],
        proposal: ProjectionProposal,
    ) -> Result:
        return answer("compute_projections", lambda: operations.compute_projections(
            company=ticker, case=case, **proposal.model_dump()))

    @router.get(f"{COMPANY_PATH}/report-tables/{{table}}", **_described(descriptions.READ_TABLE))
    def read_table(
        ticker: Company,
        table: Annotated[str, Path(description=descriptions.REPORT_TABLE_PATH)],
        argument: Annotated[str | None, Query(description=descriptions.REPORT_TABLE_ARGUMENT)] = None,
    ) -> Result:
        spec = table if argument is None else f"{table} {argument}"
        return answer("read_table", lambda: operations.read_table(company=ticker, table=spec))

    @router.post(f"{COMPANY_PATH}/web-documents", **_described(descriptions.SAVE_WEB_DOCUMENT))
    def save_web_document(ticker: Company, page: WebDocument) -> Result:
        return answer("save_web_document", lambda: operations.save_web_document(
            ticker=ticker, **page.model_dump()))

    return router
