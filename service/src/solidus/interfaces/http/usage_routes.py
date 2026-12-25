from typing import Annotated

from fastapi import APIRouter, Query

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.usage_models import UsageReport
from solidus.interfaces.wire.facade import descriptions
from solidus.runs.ports.facade import RunOperations


def build_router(operations: RunOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/usage", response_model=UsageReport, **described(descriptions.READ_USAGE))
    def read_usage(
        company: Annotated[str | None, Query(description=descriptions.USAGE_COMPANY_FILTER)] = None,
        limit: Annotated[int, Query(description=descriptions.USAGE_LIMIT)] = 50,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("read_usage", lambda: operations.read_usage(company=company, limit=limit, offset=offset))

    return router
