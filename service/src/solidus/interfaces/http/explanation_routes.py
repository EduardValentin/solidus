from typing import Annotated

from fastapi import APIRouter, Path, Query

from solidus.explanations.ports.facade import DEFAULT_ENTRIES, ExplanationOperations
from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.explanation_models import ExplainedFigure, ExplanationList
from solidus.interfaces.wire.facade import descriptions

Company = Annotated[str, Path(description=descriptions.COMPANY)]


def build_router(operations: ExplanationOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/companies/{ticker}/figures/explain", response_model=ExplainedFigure,
                **described(descriptions.EXPLAIN_FIGURE))
    def explain_figure(
        ticker: Company,
        source: Annotated[str, Query(description=descriptions.FIGURE_SOURCE)],
        name: Annotated[str, Query(description=descriptions.FIGURE_NAME)],
        period_type: Annotated[str, Query(description=descriptions.FIGURE_PERIOD_TYPE)] = "FY",
    ) -> Result:
        return answer("explain_figure", lambda: operations.explain_figure(
            ticker=ticker, source=source, name=name, period_type=period_type))

    @router.get("/explanations", response_model=ExplanationList, **described(descriptions.LIST_EXPLANATIONS))
    def list_explanations(
        kind: Annotated[str, Query(description=descriptions.EXPLANATION_KIND)],
        limit: Annotated[int, Query(description=descriptions.EXPLANATION_LIMIT)] = DEFAULT_ENTRIES,
        offset: Annotated[int, Query(description=descriptions.EXPLANATION_OFFSET)] = 0,
    ) -> Result:
        return answer("list_explanations", lambda: operations.list_explanations(
            kind=kind, limit=limit, offset=offset))

    return router
