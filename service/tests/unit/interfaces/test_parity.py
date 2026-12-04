import asyncio
import importlib
import inspect
import pkgutil

from fastapi.routing import APIRoute
from mcp import Client

from fakes import RecordingOperations
from research_data.interfaces.http.app import build_app
from research_data.interfaces.mcp.server import build_server
from research_data.usecases import operations

NOT_CALLED_BY_A_PERSON = {"JobOperations", "RunScopeOperations"}
ROUTES_THAT_SERVE_NO_OPERATION = {"health"}


def protocols():
    for found in pkgutil.iter_modules(operations.__path__, f"{operations.__name__}."):
        for _, member in inspect.getmembers(importlib.import_module(found.name), inspect.isclass):
            if member.__module__ == found.name and getattr(member, "_is_protocol", False):
                yield member


def operation_signatures() -> dict[str, inspect.Signature]:
    return {name: inspect.signature(method)
            for protocol in protocols() if protocol.__name__ not in NOT_CALLED_BY_A_PERSON
            for name, method in vars(protocol).items()
            if inspect.isfunction(method) and not name.startswith("_")}


def endpoint_names(routes) -> set[str]:
    names = set()
    for route in routes:
        if isinstance(route, APIRoute):
            names.add(route.endpoint.__name__)
        elif hasattr(route, "original_router"):
            names |= endpoint_names(route.original_router.routes)
    return names


def route_names() -> set[str]:
    return endpoint_names(build_app(RecordingOperations()).routes) - ROUTES_THAT_SERVE_NO_OPERATION


def tool_arguments() -> dict[str, set[str]]:
    async def listing():
        async with Client(build_server(RecordingOperations())) as client:
            return {tool.name: set(tool.input_schema.get("properties", {})) for tool in (await client.list_tools()).tools}
    return asyncio.run(listing())


def test_every_operation_has_a_route_and_a_tool():
    names = set(operation_signatures())
    assert len(names) == 15
    assert route_names() == names
    assert set(tool_arguments()) == names


def test_every_tool_takes_the_arguments_of_its_operation():
    offered = tool_arguments()
    for name, signature in operation_signatures().items():
        assert offered[name] == set(signature.parameters) - {"self"}, name
