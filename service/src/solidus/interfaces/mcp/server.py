from mcp.server import MCPServer

from solidus.interfaces.wire.facade import descriptions, Operations
from solidus.interfaces.mcp import collection_tools, company_tools, explanation_tools, figure_tools

SERVER_NAME = "research-data"


def build_server(operations: Operations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    collection_tools.register(server, operations.collection)
    company_tools.register(server, operations.companies)
    figure_tools.register(server, operations.figures)
    explanation_tools.register(server, operations.explanations)
    return server
