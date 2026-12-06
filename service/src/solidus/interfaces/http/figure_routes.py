from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel, Field

from solidus.figure_addresses.ports.facade import FigureOperations
from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.wire.facade import descriptions

Company = Annotated[str, Path(description=descriptions.COMPANY)]


class FigureRequest(BaseModel):
    company: str = Field(description=descriptions.COMPANY)
    source: str = Field(description=descriptions.FIGURE_SOURCE)
    name: str = Field(description=descriptions.FIGURE_NAME)
    period_type: str = Field(description=descriptions.FIGURE_PERIOD_TYPE)


def build_router(operations: FigureOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/companies/{ticker}/figures", **described(descriptions.LIST_FIGURES))
    def list_figures(ticker: Company) -> list[Result]:
        return answer("list_figures", lambda: operations.list_figures(ticker=ticker))

    @router.post("/figures/resolve", **described(descriptions.RESOLVE_FIGURE))
    def resolve_figure(request: FigureRequest) -> Result:
        return answer("resolve_figure", lambda: operations.resolve_figure(
            company=request.company, source=request.source, name=request.name, period_type=request.period_type))

    return router
