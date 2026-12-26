from typing import Annotated

from fastapi import APIRouter, Path, Query

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.projection_models import (
    ProjectionAnswer,
    ProjectionListAnswer,
    ProjectionTrackingAnswer,
    ReasoningChanges,
    TreeProposal,
    ValueChanges,
)
from solidus.interfaces.wire.facade import descriptions
from solidus.projections.ports.facade import DEFAULT_PROJECTIONS, ProjectionOperations

PROJECTION_PATH = "/companies/{ticker}/projection"

Company = Annotated[str, Path(description=descriptions.COMPANY)]


def build_router(operations: ProjectionOperations) -> APIRouter:
    router = APIRouter()

    @router.put(PROJECTION_PATH, response_model=ProjectionAnswer, **described(descriptions.SAVE_PROJECTION_TREE))
    def save_projection_tree(ticker: Company, proposal: TreeProposal) -> Result:
        return answer("save_projection_tree", lambda: operations.save_projection_tree(
            company=ticker, **proposal.model_dump()))

    @router.put(f"{PROJECTION_PATH}/cases/{{case}}/values", response_model=ProjectionAnswer,
                **described(descriptions.SET_PROJECTION_VALUES))
    def set_projection_values(
        ticker: Company,
        case: Annotated[str, Path(description=descriptions.CHANGED_CASE)],
        changes: ValueChanges,
    ) -> Result:
        return answer("set_projection_values", lambda: operations.set_projection_values(
            company=ticker, case=case, **changes.model_dump()))

    @router.put(f"{PROJECTION_PATH}/reasoning", response_model=ProjectionAnswer,
                **described(descriptions.SET_PROJECTION_REASONING))
    def set_projection_reasoning(ticker: Company, changes: ReasoningChanges) -> Result:
        return answer("set_projection_reasoning", lambda: operations.set_projection_reasoning(
            company=ticker, **changes.model_dump()))

    @router.post(f"{PROJECTION_PATH}/settle", response_model=ProjectionAnswer,
                 **described(descriptions.SETTLE_PROJECTION))
    def settle_projection(ticker: Company) -> Result:
        return answer("settle_projection", lambda: operations.settle_projection(company=ticker))

    @router.get(PROJECTION_PATH, response_model=ProjectionAnswer, **described(descriptions.READ_PROJECTION))
    def read_projection(ticker: Company) -> Result:
        return answer("read_projection", lambda: operations.read_projection(company=ticker))

    @router.get(f"{PROJECTION_PATH}/tracking", response_model=ProjectionTrackingAnswer,
                **described(descriptions.READ_PROJECTION_TRACKING))
    def read_projection_tracking(ticker: Company) -> Result:
        return answer("read_projection_tracking", lambda: operations.read_projection_tracking(company=ticker))

    @router.get("/projections", response_model=ProjectionListAnswer, **described(descriptions.LIST_PROJECTIONS))
    def list_projections(
        query: Annotated[str | None, Query(description=descriptions.PROJECTION_QUERY)] = None,
        case: Annotated[str | None, Query(description=descriptions.FILTER_CASE)] = None,
        status: Annotated[str | None, Query(description=descriptions.FILTER_STATUS)] = None,
        min_return_pct: Annotated[float | None, Query(description=descriptions.MINIMUM_RETURN)] = None,
        limit: Annotated[int, Query(description=descriptions.PROJECTION_LIMIT)] = DEFAULT_PROJECTIONS,
        offset: Annotated[int, Query(description=descriptions.PROJECTION_OFFSET)] = 0,
    ) -> Result:
        return answer("list_projections", lambda: operations.list_projections(
            query=query, case=case, status=status, min_return_pct=min_return_pct, limit=limit, offset=offset))

    return router
