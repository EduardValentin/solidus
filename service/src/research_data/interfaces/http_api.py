import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Collection
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Path, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from research_data.interfaces import descriptions
from research_data.interfaces.serial import use_case_lock
from research_data.store.sqlite_store import DatabaseBusy, SchemaMismatch, UnknownTable
from research_data.usecases import collect_company as company
from research_data.usecases import declarations, documents, mappings, prices, read, text_figures
from research_data.usecases.context import ServiceContext

logger = logging.getLogger(__name__)

TITLE = "research-data"
COMPANY_PATH = "/subjects/{subject}/companies/{ticker}"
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


def _described(description: str) -> dict[str, str]:
    return {"summary": description.split("\n", 1)[0], "description": description}


def build_app(context: ServiceContext, allowed_hosts: Collection[str] = LOCAL_HOSTS) -> FastAPI:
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
        return _answer("collect_company", lambda: company.collect_company(
            context, subject=subject, ticker=ticker).to_dict())

    @app.post(f"{COMPANY_PATH}/documents/collect", **_described(descriptions.COLLECT_DOCUMENTS))
    def collect_documents(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_documents", lambda: documents.collect_documents(
            context, subject=subject, ticker=ticker).to_dict())

    @app.post(f"{COMPANY_PATH}/price/collect", **_described(descriptions.COLLECT_PRICE))
    def collect_price(subject: Subject, ticker: Company) -> Result:
        return _answer("collect_price", lambda: prices.collect_price(context, subject=subject, ticker=ticker))

    @app.get(f"{COMPANY_PATH}/statements/{{statement}}/{{fiscal_year}}/as-filed",
             **_described(descriptions.READ_STATEMENT_AS_FILED))
    def read_statement_as_filed(
        subject: Subject,
        ticker: Company,
        statement: Annotated[str, Path(description=descriptions.STATEMENT)],
        fiscal_year: Annotated[int, Path(description=descriptions.FISCAL_YEAR)],
    ) -> Result:
        return _read("read_statement_as_filed", lambda: {"rows": read.read_statement_as_filed(
            context, subject=subject, ticker=ticker, statement=statement, fiscal_year=fiscal_year)})

    @app.post(f"{COMPANY_PATH}/mappings", **_described(descriptions.PROPOSE_MAPPING))
    def propose_mapping(subject: Subject, ticker: Company, proposal: MappingProposal) -> Result:
        return _answer("propose_mapping", lambda: mappings.propose_mapping(
            context, subject=subject, ticker=ticker, **proposal.model_dump()).to_dict())

    @app.post(f"{COMPANY_PATH}/not-reported", **_described(descriptions.DECLARE_NOT_REPORTED))
    def declare_not_reported(subject: Subject, ticker: Company, claim: NotReportedClaim) -> Result:
        return _answer("declare_not_reported", lambda: declarations.declare_not_reported(
            context, subject=subject, ticker=ticker, **claim.model_dump()).to_dict())

    @app.post(f"{COMPANY_PATH}/text-figures", **_described(descriptions.RECORD_TEXT_FIGURE))
    def record_text_figure(subject: Subject, ticker: Company, figure: QuotedFigure) -> Result:
        return _answer("record_text_figure", lambda: text_figures.record_text_figure(
            context, subject=subject, ticker=ticker, **figure.model_dump()))

    @app.get("/subjects/{subject}/tables/{table}", summary=descriptions.READ_DATA.split("\n", 1)[0],
             description=f"{descriptions.READ_DATA}\n{descriptions.QUERY_FILTERS}")
    def read_data(
        request: Request,
        subject: Subject,
        table: Annotated[str, Path(description=descriptions.TABLE)],
        ticker: Annotated[str | None, Query(description=descriptions.TICKER_FILTER)] = None,
        limit: Annotated[int, Query(description=descriptions.LIMIT)] = read.DEFAULT_ROWS,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        counts = Counter(name for name, _ in request.query_params.multi_items())
        repeated = [name for name, count in counts.items() if count > 1]
        if repeated:
            return JSONResponse({"error": f"{repeated[0]} is given more than once"}, status_code=400)
        filters = {name: value for name, value in request.query_params.items() if name not in PAGING_PARAMETERS}
        return _read("read_data", lambda: read.read_page(
            context, subject=subject, table=table, ticker=ticker, filters=filters, limit=limit, offset=offset))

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
