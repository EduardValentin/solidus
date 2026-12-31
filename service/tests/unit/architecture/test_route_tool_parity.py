import asyncio
import inspect

from fastapi.routing import APIRoute
from mcp import Client

from fakes import operations_with, tool_server
from solidus.interfaces.http.app import build_app
from solidus.interfaces.wire.tool_names import HTTP_ONLY, TOOL_ONLY
from solidus.collection.ports import operations as collection_operations
from solidus.companies.ports import operations as company_operations
from solidus.explanations.ports import operations as explanation_operations
from solidus.figure_addresses.ports import operations as figure_operations
from solidus.jobs.ports import operations as job_operations
from solidus.kpis.ports import operations as kpi_operations
from solidus.panels.ports import operations as panel_operations
from solidus.projections.ports import operations as projection_operations
from solidus.quarter_updates.ports import operations as quarter_update_operations
from solidus.research_items.ports import operations as research_operations
from solidus.runs.ports import operations as run_operations
from solidus.threads.ports import operations as thread_operations

OPERATION_MODULES = (collection_operations, company_operations, job_operations, figure_operations,
                     explanation_operations, panel_operations, research_operations,
                     projection_operations, run_operations, kpi_operations,
                     thread_operations, quarter_update_operations)

NOT_CALLED_BY_A_PERSON = {"JobOperations", "RunKind", "RunScopeOperations"}
# The stream is a transport over run_events
ROUTES_THAT_SERVE_NO_OPERATION = {"health", "stream_run_events"}


def protocols():
    for module in OPERATION_MODULES:
        for _, member in inspect.getmembers(module, inspect.isclass):
            if member.__module__ == module.__name__ and getattr(member, "_is_protocol", False):
                yield member


def operation_signatures() -> dict[str, inspect.Signature]:
    return {name: inspect.signature(method)
            for protocol in protocols()
            if protocol.__name__ not in NOT_CALLED_BY_A_PERSON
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
    return endpoint_names(build_app(operations_with()).routes) - ROUTES_THAT_SERVE_NO_OPERATION


def tool_arguments() -> dict[str, set[str]]:
    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return {tool.name: set(tool.input_schema.get("properties", {})) for tool in (await client.list_tools()).tools}
    return asyncio.run(listing())


def test_every_operation_has_a_route_and_a_tool():
    names = set(operation_signatures())
    assert len(names) == 77
    assert "JobOperations" in {protocol.__name__ for protocol in protocols()}
    assert not names & {"recover_interrupted", "work_next"}
    assert not (route_names() | set(tool_arguments())) & {"recover_interrupted", "work_next"}
    assert route_names() == names
    assert TOOL_ONLY == {"report_findings"}
    assert not route_names() & TOOL_ONLY
    assert HTTP_ONLY == {"view_document", "notebook", "save_edit"}
    assert set(tool_arguments()) == (names - HTTP_ONLY) | TOOL_ONLY


def test_no_projection_operation_takes_a_status():
    statuses = {(name, parameter)
                for name, method in vars(projection_operations.ProjectionOperations).items()
                if inspect.isfunction(method) and not name.startswith("_")
                for parameter in inspect.signature(method).parameters if parameter in ("status", "statuses")}
    assert statuses == {("list_projections", "status")}


def test_no_operation_takes_a_conclusion():
    assert not [name for name, signature in operation_signatures().items() if "conclusion" in signature.parameters]


def test_every_tool_takes_the_arguments_of_its_operation():
    offered = tool_arguments()
    for name, signature in operation_signatures().items():
        if name in HTTP_ONLY:
            continue
        assert offered[name] == set(signature.parameters) - {"self"}, name
