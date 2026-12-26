from fastapi import APIRouter

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.quarter_update_models import QuarterUpdatePreview
from solidus.interfaces.wire.facade import descriptions
from solidus.quarter_updates.ports.facade import QuarterUpdateOperations


def build_router(operations: QuarterUpdateOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/companies/{ticker}/quarter-update", response_model=QuarterUpdatePreview,
                **described(descriptions.PREVIEW_QUARTER_UPDATE))
    def preview_quarter_update(ticker: str) -> Result:
        return answer("preview_quarter_update", lambda: operations.preview_quarter_update(ticker=ticker))

    return router
