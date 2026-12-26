from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp

from solidus.interfaces.wire.facade import descriptions, Operations
from solidus.interfaces.mcp import (
    collection_tools,
    company_tools,
    document_tools,
    explanation_tools,
    figure_tools,
    kpi_tools,
    panel_tools,
    projection_tools,
    quarter_update_tools,
    research_tools,
    run_tools,
    thread_tools,
    usage_tools,
)
from solidus.interfaces.mcp.run_scope import run_gate
from solidus.runs.ports.facade import RunScopeOperations

SERVER_NAME = "research-data"


@dataclass(frozen=True)
class ToolEndpoint:
    handler: ASGIApp
    lifespan: Callable[[], AbstractAsyncContextManager[None]]


def build_server(operations: Operations, run_scope: RunScopeOperations, run_header: str) -> MCPServer:
    gate = run_gate(run_scope, run_header)
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    collection_tools.register(server, operations.collection, gate)
    company_tools.register(server, operations.companies, gate)
    figure_tools.register(server, operations.figures, gate)
    explanation_tools.register(server, operations.explanations, gate)
    panel_tools.register(server, operations.panels, gate)
    research_tools.register(server, operations.research, gate)
    projection_tools.register(server, operations.projections, gate)
    document_tools.register(server, operations.documents, gate)
    run_tools.register(server, operations.runs, run_scope, gate)
    kpi_tools.register(server, operations.kpis, gate)
    thread_tools.register(server, operations.threads, gate)
    usage_tools.register(server, operations.runs, gate)
    quarter_update_tools.register(server, operations.quarter_updates, gate)
    return server


def build_tool_endpoint(operations: Operations, run_scope: RunScopeOperations, run_header: str) -> ToolEndpoint:
    server = build_server(operations, run_scope, run_header)
    # The app serving the endpoint refuses foreign hosts and origins on every route
    transport = server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return ToolEndpoint(handler=transport.routes[0].app, lifespan=server.session_manager.run)
