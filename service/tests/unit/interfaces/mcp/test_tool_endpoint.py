import anyio
import pytest
from mcp import Client
from starlette.testclient import TestClient

from fakes import RecordingOperations, operations_with
from solidus.collection.usecases.service import ContextOperations
from solidus.interfaces.http.facade import build_app, TOOL_PATH
from solidus.interfaces.mcp.facade import build_server, build_tool_endpoint

HEADERS = {"Accept": "application/json, text/event-stream"}


def stub_operations(recorded):
    return operations_with(collection=recorded, companies=recorded, figures=recorded)


def rpc(client, method, params=None, headers=None, **options):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post(TOOL_PATH, json=message, headers={**HEADERS, **(headers or {})}, **options)


@pytest.fixture
def recorded():
    return RecordingOperations()


@pytest.fixture
def client(recorded):
    operations = stub_operations(recorded)
    app = build_app(operations, tool_endpoint=build_tool_endpoint(operations))
    with TestClient(app, base_url="http://localhost") as served:
        yield served


def test_the_endpoint_holds_a_handler_and_a_lifespan(recorded):
    endpoint = build_tool_endpoint(stub_operations(recorded))
    assert callable(endpoint.handler) and callable(endpoint.lifespan)


def test_every_tool_is_listed_over_http(client, recorded):
    async def registered():
        async with Client(build_server(stub_operations(recorded))) as in_memory:
            return [tool.name for tool in (await in_memory.list_tools()).tools]

    listed = rpc(client, "tools/list").json()["result"]["tools"]
    assert [tool["name"] for tool in listed] == anyio.run(registered)


def test_a_tool_call_reaches_its_operation(client, recorded):
    response = rpc(client, "tools/call", {"name": "collect_company", "arguments": {"ticker": "MINI"}})
    assert response.json()["result"]["structuredContent"] == {"operation": "collect_company"}
    assert recorded.calls == [("collect_company", {"ticker": "MINI"})]


def test_the_tool_path_is_answered_without_a_redirect(client):
    response = rpc(client, "tools/list", follow_redirects=False)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"


def test_the_app_without_an_endpoint_has_no_tool_path(recorded):
    with TestClient(build_app(stub_operations(recorded)), base_url="http://localhost") as served:
        assert rpc(served, "tools/list").status_code == 404


COLLECT = {"name": "collect_company", "arguments": {"ticker": "MINI"}}


def test_a_tool_call_for_a_foreign_host_is_a_400(client, recorded):
    response = rpc(client, "tools/call", COLLECT, headers={"Host": "evil.example"})
    assert response.status_code == 400
    assert response.json() == {"error": "this service does not answer on this host"}
    assert recorded.calls == []


def test_a_tool_call_from_another_website_is_a_403(client, recorded):
    response = rpc(client, "tools/call", COLLECT, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert response.json() == {"error": "requests from other websites are not accepted"}
    assert recorded.calls == []


def test_a_table_read_over_http_equals_the_route(collected_mini):
    operations = operations_with(collection=ContextOperations(collected_mini))
    app = build_app(operations, tool_endpoint=build_tool_endpoint(operations))
    with TestClient(app, base_url="http://localhost") as served:
        arguments = {"company": "MINI", "table": "income_statement"}
        from_tool = rpc(served, "tools/call", {"name": "read_table", "arguments": arguments})
        from_route = served.get("/api/companies/MINI/report-tables/income_statement")
    assert from_route.status_code == 200
    assert from_tool.json()["result"]["structuredContent"] == from_route.json()
