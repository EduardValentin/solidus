import asyncio
from contextlib import closing
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from fakes import InMemoryJobQueue, InMemoryRunStore, InMemoryStorage, operations_with, tool_server
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company
from solidus.runs.ports.facade import ModelUsage
from solidus.runs.usecases.facade import RunPorts, RunService

USAGE = (ModelUsage("small-model", 10, 20, 30, 40),)


@pytest.fixture
def service() -> RunService:
    storage, runs = InMemoryStorage(), InMemoryRunStore()
    with closing(storage.open()) as store:
        store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
        store.mark_loaded("ACME", datetime.now(UTC))
    run = runs.create("single_agent", "ACME", {"agent": "data-collector"}, 2.0)
    runs.set_usage(run.id, USAGE, 0.25)
    return RunService(RunPorts(runs, storage, InMemoryJobQueue(), (), 50, "subscription"))


@pytest.fixture
def client(service) -> TestClient:
    return TestClient(build_app(operations_with(runs=service), allowed_hosts=("testserver",)))


def test_the_route_answers_with_runs_totals_and_the_note(client, service):
    response = client.get("/api/usage")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body == service.read_usage(company=None, limit=50, offset=0)
    assert [run["work"] for run in body["runs"]] == ["single_agent/data-collector"]
    assert body["totals"]["all"]["estimated_usd"] == 0.25
    assert body["estimate_note"] == "estimated at API list prices; the subscription is not charged per run"


def test_the_tool_gives_the_same_answer_as_the_route(client, service):
    async def read():
        async with Client(tool_server(operations_with(runs=service))) as session:
            return (await session.call_tool("read_usage", {"company": "ACME", "limit": 1})).structured_content

    assert asyncio.run(read()) == client.get("/api/usage", params={"company": "ACME", "limit": 1}).json()


def test_a_refusal_is_422_with_its_reasons(client):
    response = client.get("/api/usage", params={"limit": 500, "offset": -1})

    reasons = ["limit must be between 1 and 100", "offset must be 0 or more"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


def test_each_route_declares_its_answer(client):
    answer = client.get("/openapi.json").json()["paths"]["/api/usage"]["get"]["responses"]["200"]

    assert answer["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/UsageReport"}
