from mcp.server import MCPServer

from solidus.interfaces.wire.facade import descriptions
from solidus.interfaces.mcp.collection_tools import register
from solidus.collection.ports.facade import CollectionOperations

SERVER_NAME = "research-data"


def build_server(operations: CollectionOperations) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=descriptions.INSTRUCTIONS)
    register(server, operations)
    return server
