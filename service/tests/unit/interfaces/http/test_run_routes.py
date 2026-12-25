import json
import threading
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from fakes import FakeAgentDefinitions, InMemoryJobQueue, InMemoryRunStore, InMemoryStorage, operations_with
from solidus.interfaces.http import run_routes
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company
from solidus.run_plans.plans.facade import SingleAgentPlan
from solidus.runs.ports.facade import AgentDefinition, ModelUsage, RunStep
from solidus.runs.usecases.facade import RunPorts, RunService

COLLECTOR = AgentDefinition("data-collector", "Collects.", "You collect.", ("read_data",), "small", "low", False)
START = {"kind": "single_agent", "company": "ACME",
         "request": {"agent": "data-collector", "input": "Read revenue."}}


@pytest.fixture
def runs() -> InMemoryRunStore:
    return InMemoryRunStore()


@pytest.fixture
def client(runs) -> TestClient:
    storage = InMemoryStorage()
    with closing(storage.open()) as store:
        store.register_company(Company("ACME", "0000000002", "ACME", "1231"))
        store.mark_loaded("ACME", datetime.now(UTC))
    service = RunService(RunPorts(runs, storage, InMemoryJobQueue(),
                                  (SingleAgentPlan(FakeAgentDefinitions(COLLECTOR)),), 50, "subscription"))
    return TestClient(build_app(operations_with(runs=service), allowed_hosts=("testserver",)))


@pytest.fixture(autouse=True)
def quick_polls(monkeypatch):
    monkeypatch.setattr(run_routes, "POLL_SECONDS", 0.01)


def started_run(client) -> int:
    response = client.post("/api/runs", json=START)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def end(runs, run_id) -> None:
    runs.add_event(run_id, None, "run_finished", {"outcome": "completed", "error": None})
    runs.finish(run_id, "completed", None, "done", None)


def frames(text: str) -> list[dict]:
    return [dict(line.split(": ", 1) for line in block.splitlines()) for block in text.split("\n\n") if block]


def test_a_reconnect_replays_only_what_came_after(client, runs):
    run_id = started_run(client)
    for text in ("one", "two", "three"):
        runs.add_event(run_id, "agent", "text", {"text": text})
    end(runs, run_id)

    stream = f"/api/runs/{run_id}/events/stream"
    after = frames(client.get(stream, params={"after": 2}).text)
    reconnected = frames(client.get(stream, params={"after": 1}, headers={"Last-Event-ID": "2"}).text)

    assert [(frame.get("id"), frame["event"]) for frame in after] == [("3", "text"), ("4", "run_finished"),
                                                                     (None, "end")]
    assert reconnected == after
    assert json.loads(after[0]["data"])["payload"] == {"text": "three"}


def test_the_stream_ends_when_the_run_has_ended(client, runs):
    run_id = started_run(client)
    runs.add_event(run_id, None, "run_started", {})
    finish = threading.Timer(0.1, end, (runs, run_id))
    finish.start()

    response = client.get(f"/api/runs/{run_id}/events/stream")

    finish.join()
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [frame["event"] for frame in frames(response.text)] == ["run_started", "run_finished", "end"]


def test_the_stream_sends_every_event_of_a_long_run(client, runs):
    run_id = started_run(client)
    for number in range(run_routes.EVENTS_PER_READ + 1):
        runs.add_event(run_id, "agent", "text", {"text": str(number)})
    end(runs, run_id)

    received = frames(client.get(f"/api/runs/{run_id}/events/stream").text)

    assert [frame["id"] for frame in received[:-1]] == [str(seq) for seq in range(1, run_routes.EVENTS_PER_READ + 3)]


def test_a_refused_start_is_a_422_with_every_reason(client):
    response = client.post("/api/runs", json={**START, "kind": "other", "company": "NOPE"})

    reasons = ["kind other is not a kind of run; use one of single_agent",
               "NOPE is not loaded; load it with request_load first"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


@pytest.mark.parametrize("method, path", [
    ("get", "/api/runs/9"), ("get", "/api/runs/9/events"), ("get", "/api/runs/9/events/stream"),
    ("post", "/api/runs/9/cancel"), ("post", "/api/runs/9/continue"),
])
def test_an_unknown_run_is_a_404(client, method, path):
    response = getattr(client, method)(path, **({"json": {}} if path.endswith("/continue") else {}))

    assert (response.status_code, response.json()) == (404, {"error": "no run 9"})


def test_the_routes_read_and_cancel_a_run(client):
    run_id = started_run(client)

    assert client.get(f"/api/runs/{run_id}").json()["status_label"] == "waiting"
    assert [run["id"] for run in client.get("/api/runs", params={"active": True}).json()["runs"]] == [run_id]
    assert client.get("/api/run-kinds").json() == {
        "kinds": [{"kind": "single_agent", "default_budget_usd": 2.0}], "budget_limit_usd": 50}
    assert client.post(f"/api/runs/{run_id}/cancel").json()["status"] == "cancelled"
    events = client.get(f"/api/runs/{run_id}/events").json()
    assert ([event["kind"] for event in events["events"]], events["more"]) == (["run_finished"], 0)


def test_each_route_declares_its_answer(client):
    paths = client.get("/openapi.json").json()["paths"]
    declared = {
        ("post", "/api/runs"): "Run",
        ("get", "/api/runs/{run_id}"): "Run",
        ("get", "/api/runs"): "RunList",
        ("get", "/api/run-kinds"): "RunKindList",
        ("get", "/api/runs/{run_id}/events"): "RunEventList",
        ("post", "/api/runs/{run_id}/cancel"): "Run",
        ("post", "/api/runs/{run_id}/continue"): "Run",
    }

    for (method, path), model in declared.items():
        answer = paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert answer == {"$ref": f"#/components/schemas/{model}"}, path
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert schemas["Run"]["properties"]["steps"]["items"] == {"$ref": "#/components/schemas/RunStepAnswer"}


def test_a_run_is_read_with_its_steps(client, runs):
    run_id = started_run(client)
    runs.add_steps(run_id, [RunStep(run_id, "summary", 1, "Summary", None),
                            RunStep(run_id, "collect.ACME", 0, "collect.ACME", "data-collector")])
    runs.start_step(run_id, "collect.ACME")
    [collect, _] = runs.steps(run_id)
    runs.finish_step(run_id, "collect.ACME", replace(
        collect, status="done", outcome="completed", text="kept back", usage=(ModelUsage("small-model", 1, 2, 3, 4),),
        estimated_usd=0.25))

    steps = client.get(f"/api/runs/{run_id}").json()["steps"]

    assert steps[0] == {
        "key": "collect.ACME", "label": "collect.ACME", "agent": "data-collector", "status": "done",
        "outcome": "completed", "error": None, "findings": [], "estimated_usd": 0.25, "attempts": 1,
        "usage": [{"model": "small-model", "input_tokens": 1, "output_tokens": 2, "cache_read_tokens": 3,
                   "cache_write_tokens": 4}],
        "started_at": steps[0]["started_at"], "finished_at": steps[0]["finished_at"]}
    assert steps[0]["finished_at"] is not None
    assert (steps[1]["key"], steps[1]["status"], steps[1]["started_at"]) == ("summary", "waiting", None)


def test_continuing_a_working_run_is_a_422(client, runs):
    run_id = started_run(client)
    runs.start(run_id)

    response = client.post(f"/api/runs/{run_id}/continue", json={})

    reason = "run 1 is running; only a failed, cancelled or budget-reached run can be continued"
    assert (response.status_code, response.json()) == (422, {"error": reason, "reasons": [reason]})


def test_a_run_is_continued_with_a_further_amount(client, runs):
    run_id = started_run(client)
    client.post(f"/api/runs/{run_id}/cancel")

    continued = client.post(f"/api/runs/{run_id}/continue", json={"budget_usd": 3}).json()

    assert (continued["status"], continued["budget_usd"]) == ("queued", 3)
