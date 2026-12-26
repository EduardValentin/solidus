import asyncio

from fastapi.testclient import TestClient
from mcp import Client

from fakes import RecordingOperations, operations_with, tool_server
from solidus.interfaces.http.app import build_app
from solidus.quarter_updates.ports.facade import CompanyNotLoaded

ROUTE = "/api/companies/{ticker}/quarter-update"


def client_of(quarter_updates) -> TestClient:
    return TestClient(build_app(operations_with(quarter_updates=quarter_updates), allowed_hosts=("testserver",)))


def not_loaded() -> RecordingOperations:
    operations = RecordingOperations()
    operations.failure = CompanyNotLoaded("ACME is not loaded; load it with request_load first")
    return operations


def test_each_route_declares_its_answer():
    paths = client_of(RecordingOperations()).get("/openapi.json").json()["paths"]

    answer = paths[ROUTE]["get"]["responses"]["200"]["content"]["application/json"]["schema"]

    assert answer == {"$ref": "#/components/schemas/QuarterUpdatePreview"}


def test_the_route_answers_with_every_field_of_the_preview():
    response = client_of(RecordingOperations()).get(ROUTE.format(ticker="MINI"))

    assert response.status_code == 200, response.text
    assert response.json() == RecordingOperations().preview_quarter_update(ticker="MINI")


def test_a_company_not_loaded_is_404():
    response = client_of(not_loaded()).get(ROUTE.format(ticker="ACME"))

    assert response.status_code == 404
    assert response.json() == {"error": "ACME is not loaded; load it with request_load first"}


def test_the_tool_says_a_company_is_not_loaded_in_the_same_words():
    async def preview():
        async with Client(tool_server(operations_with(quarter_updates=not_loaded()))) as client:
            return (await client.call_tool("preview_quarter_update", {"ticker": "ACME"})).structured_content

    assert asyncio.run(preview()) == {"error": "ACME is not loaded; load it with request_load first"}
