from collections.abc import Callable

from mcp.server import MCPServer

from solidus.interfaces.mcp.answers import Result

Tool = Callable[..., Result]


def tool_registration(server: MCPServer) -> Callable[[str], Callable[[Tool], Tool]]:
    def described(description: str) -> Callable[[Tool], Tool]:
        def add(tool: Tool) -> Tool:
            server.add_tool(tool, description=description)
            return tool

        return add

    return described
