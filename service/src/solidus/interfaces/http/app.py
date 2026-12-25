from collections.abc import Awaitable, Callable, Collection
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from solidus.interfaces.http.answers import Result
from solidus.interfaces.http import collection_routes, company_routes, explanation_routes, figure_routes
from solidus.interfaces.wire.facade import Operations

TITLE = "research-data"
API_PREFIX = "/api"
LOCAL_HOSTS = ("localhost", "127.0.0.1")
FOREIGN_HOST = "this service only answers on localhost"
FOREIGN_ORIGIN = "requests from other websites are not accepted"


def build_app(operations: Operations, allowed_hosts: Collection[str] = LOCAL_HOSTS) -> FastAPI:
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

    @app.get(f"{API_PREFIX}/health", summary="Says whether the service is running.")
    async def health() -> Result:
        return {"status": "ok"}

    app.include_router(collection_routes.build_router(operations.collection), prefix=API_PREFIX)
    app.include_router(company_routes.build_router(operations.companies), prefix=API_PREFIX)
    app.include_router(figure_routes.build_router(operations.figures), prefix=API_PREFIX)
    app.include_router(explanation_routes.build_router(operations.explanations), prefix=API_PREFIX)
    return app


def _hostname(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None
