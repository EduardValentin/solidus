from collections.abc import AsyncIterator, Awaitable, Callable, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp

from solidus.interfaces.http.answers import Result
from solidus.interfaces.http.static_files import mount_frontend
from solidus.interfaces.http import (
    collection_routes,
    company_routes,
    document_routes,
    explanation_routes,
    figure_routes,
    kpi_routes,
    panel_routes,
    projection_routes,
    quarter_update_routes,
    research_routes,
    run_routes,
    thread_routes,
    usage_routes,
)
from solidus.interfaces.wire.facade import Operations

TITLE = "research-data"
API_PREFIX = "/api"
TOOL_PATH = "/mcp"
LOCAL_HOSTS = ("localhost", "127.0.0.1")
FOREIGN_HOST = "this service does not answer on this host"
FOREIGN_ORIGIN = "requests from other websites are not accepted"


class MountedEndpoint(Protocol):
    @property
    def handler(self) -> ASGIApp: ...

    @property
    def lifespan(self) -> Callable[[], AbstractAsyncContextManager[None]]: ...


def build_app(
    operations: Operations,
    allowed_hosts: Collection[str] = LOCAL_HOSTS,
    *,
    tool_endpoint: MountedEndpoint | None = None,
    base_path: str = "",
    frontend_dir: Path | None = None,
) -> FastAPI:
    app = FastAPI(
        title=TITLE,
        lifespan=None if tool_endpoint is None else _running(tool_endpoint),
        docs_url=f"{base_path}/docs",
        redoc_url=f"{base_path}/redoc",
        openapi_url=f"{base_path}/openapi.json",
        swagger_ui_oauth2_redirect_url=f"{base_path}/docs/oauth2-redirect",
    )
    api_prefix = f"{base_path}{API_PREFIX}"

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

    @app.get(f"{api_prefix}/health", summary="Says whether the service is running.")
    async def health() -> Result:
        return {"status": "ok"}

    app.include_router(collection_routes.build_router(operations.collection), prefix=api_prefix)
    app.include_router(company_routes.build_router(operations.companies), prefix=api_prefix)
    app.include_router(figure_routes.build_router(operations.figures), prefix=api_prefix)
    app.include_router(explanation_routes.build_router(operations.explanations), prefix=api_prefix)
    app.include_router(panel_routes.build_router(operations.panels), prefix=api_prefix)
    app.include_router(research_routes.build_router(operations.research), prefix=api_prefix)
    app.include_router(projection_routes.build_router(operations.projections), prefix=api_prefix)
    app.include_router(document_routes.build_router(operations.documents), prefix=api_prefix)
    app.include_router(run_routes.build_router(operations.runs), prefix=api_prefix)
    app.include_router(kpi_routes.build_router(operations.kpis), prefix=api_prefix)
    app.include_router(thread_routes.build_router(operations.threads), prefix=api_prefix)
    app.include_router(usage_routes.build_router(operations.runs), prefix=api_prefix)
    app.include_router(quarter_update_routes.build_router(operations.quarter_updates), prefix=api_prefix)
    if tool_endpoint is not None:
        # A mount would answer the bare path with a redirect to it with a slash
        app.router.routes.append(Route(f"{base_path}{TOOL_PATH}", endpoint=tool_endpoint.handler))
    if frontend_dir is not None:
        mount_frontend(app, frontend_dir, base_path)
    return app


def _running(endpoint: MountedEndpoint) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with endpoint.lifespan():
            yield

    return lifespan


def _hostname(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None
