import asyncio

from mcp import Client

from fakes import operations_with
from solidus.interfaces.mcp.server import build_server
from solidus.interfaces.wire.facade import tool_names


def test_the_tool_names_are_those_the_tool_server_offers():
    async def listing():
        async with Client(build_server(operations_with())) as client:
            return {tool.name for tool in (await client.list_tools()).tools}

    assert tool_names() == asyncio.run(listing())
