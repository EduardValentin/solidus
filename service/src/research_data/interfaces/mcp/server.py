from mcp.server import MCPServer

from research_data.interfaces import descriptions
from research_data.interfaces.mcp.collection_tools import register
from research_data.usecases.operations import CollectionOperations

SERVER_NAME = "research-data"


def build_server(operations: CollectionOperations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    register(server, operations)
    return server
