from mcp.server import MCPServer

from solidus.interfaces.wire.facade import descriptions, Operations
from solidus.interfaces.mcp import collection_tools, company_tools

SERVER_NAME = "research-data"


def build_server(operations: Operations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    collection_tools.register(server, operations.collection)
    company_tools.register(server, operations.companies)
    return server
