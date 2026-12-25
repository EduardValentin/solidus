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
    panel_tools,
    projection_tools,
    research_tools,
)

SERVER_NAME = "research-data"


@dataclass(frozen=True)
class ToolEndpoint:
    handler: ASGIApp
    lifespan: Callable[[], AbstractAsyncContextManager[None]]


def build_server(operations: Operations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    collection_tools.register(server, operations.collection)
    company_tools.register(server, operations.companies)
    figure_tools.register(server, operations.figures)
    explanation_tools.register(server, operations.explanations)
    panel_tools.register(server, operations.panels)
    research_tools.register(server, operations.research)
    projection_tools.register(server, operations.projections)
    document_tools.register(server, operations.documents)
    return server


def build_tool_endpoint(operations: Operations) -> ToolEndpoint:
    server = build_server(operations)
    # The app serving the endpoint refuses foreign hosts and origins on every route
    transport = server.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return ToolEndpoint(handler=transport.routes[0].app, lifespan=server.session_manager.run)
