import pytest
from fastapi.testclient import TestClient

from fakes import InMemoryThreadStore, operations_with
from solidus.interfaces.http.app import build_app
from solidus.threads.usecases.facade import ThreadPorts, ThreadService

THREAD = "/api/companies/NKE/thread"


@pytest.fixture
def client() -> TestClient:
    runs: dict[int, dict] = {}

    def start_reply(company: str, text: str, scope: str, resume) -> dict:
        run = {"id": len(runs) + 1, "status": "completed", "status_label": "done", "result": "An answer.",
               "error": None}
        runs[run["id"]] = run
        return run

    ports = ThreadPorts(InMemoryThreadStore(), start_reply, runs.__getitem__, lambda run_id: [],
                        lambda company: set(),
                        lambda company: f"Company: {company}" if company == "NKE" else None,
                        lambda company: company == "NKE")
    return TestClient(build_app(operations_with(threads=ThreadService(ports)), allowed_hosts=("testserver",)))


def test_a_refusal_is_422_with_its_reasons(client):
    response = client.post("/api/companies/LULU/thread", json={"text": " "})

    reasons = ["text is required; write the question or the request",
               "LULU is not loaded; load it with request_load first"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


def test_the_history_is_read_by_page_and_filter(client):
    first = client.post(THREAD, json={"text": "Why did the margin fall?"}).json()
    client.post(THREAD, json={"text": "How much debt?"})
    client.post(THREAD, json={"text": "And the year before?", "follow_up_to": first["message"]["id"]})

    newest = client.get(THREAD, params={"limit": 1}).json()
    older = client.get(THREAD, params={"limit": 1, "offset": 1}).json()
    found = client.get(THREAD, params={"search": "MARGIN"}).json()

    assert ([group["question"] for group in newest["groups"]], newest["more"]) == (["Why did the margin fall?"], 1)
    assert ([group["question"] for group in older["groups"]], older["more"]) == (["How much debt?"], 0)
    assert [(group["question_id"], group["follow_ups"]) for group in found["groups"]] == [(first["question_id"], 1)]


def test_a_refused_retry_is_422(client):
    response = client.post(f"{THREAD}/9/retry")

    assert response.status_code == 422
    assert response.json()["reasons"] == ["NKE has no message 9; list the questions with thread"]


def test_each_route_declares_its_answer(client):
    paths = client.get("/openapi.json").json()["paths"]
    declared = {
        ("post", "/api/companies/{ticker}/thread"): "SentMessage",
        ("post", "/api/companies/{ticker}/thread/{message_id}/retry"): "SentMessage",
        ("get", "/api/companies/{ticker}/thread"): "Thread",
    }

    for (method, path), model in declared.items():
        answer = paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert answer == {"$ref": f"#/components/schemas/{model}"}, path


def test_projection_history_is_separate_before_search_and_paging(client):
    first = client.post(THREAD, json={"scope": "projection", "text": "Margin assumption?"}).json()
    client.post(THREAD, json={"follow_up_to": first["question_id"], "text": "Which margin?"})
    client.post(THREAD, json={"text": "Reported margin?"})

    scoped = client.get(THREAD, params={"scope": "projection", "search": "margin", "limit": 1}).json()
    general = client.get(THREAD).json()
    conflict = client.post(THREAD, json={"follow_up_to": first["question_id"], "scope": "company", "text": "Why?"})

    assert [group["question"] for group in general["groups"]] == ["Reported margin?"]
    assert [(group["question"], group["follow_ups"]) for group in scoped["groups"]] == [("Margin assumption?", 1)]
    assert scoped["more"] == 0
    assert conflict.status_code == 422
