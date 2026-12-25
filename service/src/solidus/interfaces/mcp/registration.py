import inspect
from collections.abc import Callable
from functools import wraps
from typing import Protocol

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from solidus.interfaces.mcp.answers import Result
from solidus.interfaces.mcp.run_scope import RunGate, ToolScope

Tool = Callable[..., Result]
REQUEST = "mcp_request"


class Described(Protocol):
    def __call__(self, description: str, *, scope: ToolScope) -> Callable[[Tool], Tool]: ...


def tool_registration(server: MCPServer, gate: RunGate) -> Described:
    def described(description: str, *, scope: ToolScope) -> Callable[[Tool], Tool]:
        def add(tool: Tool) -> Tool:
            server.add_tool(_gated(tool, scope, gate), description=description)
            return tool

        return add

    return described


def _gated(tool: Tool, scope: ToolScope, gate: RunGate) -> Tool:
    signature = inspect.signature(tool)
    if scope.company_parameter not in (None, *signature.parameters):
        raise ValueError(f"{tool.__name__} has no parameter {scope.company_parameter}, which its scope names")

    @wraps(tool)
    def gated(**arguments) -> Result:
        request: Context = arguments.pop(REQUEST)
        return gate.call(tool.__name__, scope, request.headers, arguments, tool)

    # The server fills a parameter of type Context itself and leaves it out of the tool's schema
    context = inspect.Parameter(REQUEST, inspect.Parameter.KEYWORD_ONLY, annotation=Context)
    gated.__signature__ = signature.replace(parameters=[*signature.parameters.values(), context])
    gated.__annotations__ = {**tool.__annotations__, REQUEST: Context}
    return gated
