import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Collection
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Path, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, WithJsonSchema

from research_data.interfaces import descriptions
from research_data.interfaces.serial import use_case_lock
from research_data.usecases.operations import DEFAULT_ROWS, CollectionOperations
from research_data.usecases.errors import DatabaseBusy, SchemaMismatch, UnknownTable

logger = logging.getLogger(__name__)

TITLE = "research-data"
COMPANY_PATH = "/subjects/{subject}/companies/{ticker}"
REPORTS_PATH = "/subjects/{subject}/reports"
PAGING_PARAMETERS = {"ticker", "limit", "offset"}
LOCAL_HOSTS = ("localhost", "127.0.0.1")
FOREIGN_HOST = "this service only answers on localhost"
FOREIGN_ORIGIN = "requests from other websites are not accepted"

Result = dict[str, Any]

Subject = Annotated[str, Path(description=descriptions.SUBJECT)]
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


class ReportFile(BaseModel):
    report: str = Field(description=descriptions.REPORT)


class WebDocument(BaseModel):
    url: str = Field(description=descriptions.WEB_ADDRESS)
    name: str = Field(description=descriptions.WEB_DOCUMENT_NAME)


def _described(description: str) -> dict[str, str]:
    return {"summary": description.split("\n", 1)[0], "description": description}


def build_app(operations: CollectionOperations, allowed_hosts: Collection[str] = LOCAL_HOSTS) -> FastAPI:
    app = FastAPI(title=TITLE)

    @app.middleware("http")
    async def answer_local_requests_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if _hostname(f"//{request.headers.get('host', '')}") not in allowed_hosts:
            return JSONResponse({"error": FOREIGN_HOST}, status_code=400)
        origin = request.headers.get("origin")
        if origin is not None and _hostname(origin) not in allowed_hosts:
            return JSONResponse({"error": FOREIGN_ORIGIN}, status_code=403)
        return await call_next(request)

    @app.get("/health", summary="Says whether the service is running.")
    async def health() -> Result:
        return {"status": "ok"}

    @app.post(f"{COMPANY_PATH}/collect", **_described(descriptions.COLLECT_COMPANY))
    def collect_company(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_company", lambda: operations.collect_company(subject=subject, ticker=ticker))

    @app.post(f"{COMPANY_PATH}/documents/collect", **_described(descriptions.COLLECT_DOCUMENTS))
    def collect_documents(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_documents", lambda: operations.collect_documents(subject=subject, ticker=ticker))

    @app.post(f"{COMPANY_PATH}/price/collect", **_described(descriptions.COLLECT_PRICE))
    def collect_price(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_price", lambda: operations.collect_price(subject=subject, ticker=ticker))

    @app.get(f"{COMPANY_PATH}/statements/{{statement}}/{{fiscal_year}}/as-filed",
             **_described(descriptions.READ_STATEMENT_AS_FILED))
    def read_statement_as_filed(
        subject: Subject,
        ticker: Company,
        statement: Annotated[str, Path(description=descriptions.STATEMENT)],
        fiscal_year: Annotated[int, Path(description=descriptions.FISCAL_YEAR)],
    ) -> Result:
        return _read("read_statement_as_filed", lambda: {"rows": operations.read_statement_as_filed(
            subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @app.post(f"{COMPANY_PATH}/mappings", **_described(descriptions.PROPOSE_MAPPING))
    def propose_mapping(subject: Subject, ticker: Company, proposal: MappingProposal) -> Result:
        return _answer("propose_mapping", lambda: operations.propose_mapping(
            subject=subject, ticker=ticker, **proposal.model_dump()))

    @app.post(f"{COMPANY_PATH}/not-reported", **_described(descriptions.DECLARE_NOT_REPORTED))
    def declare_not_reported(subject: Subject, ticker: Company, claim: NotReportedClaim) -> Result:
        return _answer("declare_not_reported", lambda: operations.declare_not_reported(
            subject=subject, ticker=ticker, **claim.model_dump()))

    @app.post(f"{COMPANY_PATH}/text-figures", **_described(descriptions.RECORD_TEXT_FIGURE))
    def record_text_figure(subject: Subject, ticker: Company, figure: QuotedFigure) -> Result:
        return _answer("record_text_figure", lambda: operations.record_text_figure(
            subject=subject, ticker=ticker, **figure.model_dump()))

    @app.get("/subjects/{subject}/tables/{table}", summary=descriptions.READ_DATA.split("\n", 1)[0],
             description=f"{descriptions.READ_DATA}\n{descriptions.QUERY_FILTERS}")
    def read_data(
        request: Request,
        subject: Subject,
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
        return _read("read_data", lambda: operations.read_data(
            subject=subject, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

    @app.post(f"{COMPANY_PATH}/breakdowns", **_described(descriptions.PROPOSE_BREAKDOWN))
    def propose_breakdown(subject: Subject, ticker: Company, proposal: BreakdownProposal) -> Result:
        return _answer("propose_breakdown", lambda: operations.propose_breakdown(
            subject=subject, ticker=ticker, **proposal.model_dump()))

    @app.put("/subjects/{subject}/projections/{case}", **_described(descriptions.COMPUTE_PROJECTIONS))
    def compute_projections(
        subject: Subject,
        case: Annotated[str, Path(description=descriptions.PROJECTION_CASE)],
        proposal: ProjectionProposal,
    ) -> Result:
        return _answer("compute_projections", lambda: operations.compute_projections(
            subject=subject, case=case, **proposal.model_dump()))

    @app.get("/subjects/{subject}/report-tables/{table}", **_described(descriptions.READ_TABLE))
    def read_table(
        subject: Subject,
        table: Annotated[str, Path(description=descriptions.REPORT_TABLE_PATH)],
        argument: Annotated[str | None, Query(description=descriptions.REPORT_TABLE_ARGUMENT)] = None,
    ) -> Result:
        spec = table if argument is None else f"{table} {argument}"
        return _answer("read_table", lambda: operations.read_table(subject=subject, table=spec))

    @app.post(f"{REPORTS_PATH}/place", **_described(descriptions.PLACE_TABLES))
    def place_tables(subject: Subject, body: ReportFile) -> Result:
        return _answer("place_tables", lambda: operations.place_tables(subject=subject, report=body.report))

    @app.post(f"{REPORTS_PATH}/check", **_described(descriptions.CHECK_REPORT))
    def check_report(subject: Subject, body: ReportFile) -> Result:
        return _answer("check_report", lambda: operations.check_report(subject=subject, report=body.report))

    @app.post(f"{COMPANY_PATH}/web-documents", **_described(descriptions.SAVE_WEB_DOCUMENT))
    def save_web_document(subject: Subject, ticker: Company, page: WebDocument) -> Result:
        return _answer("save_web_document", lambda: operations.save_web_document(
            subject=subject, ticker=ticker, **page.model_dump()))

    @app.post("/index", **_described(descriptions.UPDATE_INDEX))
    def update_index() -> Result:
        return _answer("update_index", lambda: operations.update_index())

    return app


def _hostname(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def _answer(operation: str, call: Callable[[], Result]) -> Result | JSONResponse:
    with use_case_lock:
        return _read(operation, call)


def _read(operation: str, call: Callable[[], Result]) -> Result | JSONResponse:
    try:
        return call()
    except UnknownTable as error:
        return JSONResponse({"error": str(error)}, status_code=404)
    except SchemaMismatch as error:
        return JSONResponse({"error": str(error)}, status_code=409)
    except DatabaseBusy as error:
        return JSONResponse({"error": str(error)}, status_code=503)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except Exception as error:
        logger.exception("the %s operation failed", operation)
        return JSONResponse({"error": f"internal error: {type(error).__name__}: {error}"}, status_code=500)
