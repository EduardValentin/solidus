from fastapi.testclient import TestClient

from fakes import operations_with, RecordingOperations
from solidus.interfaces.http.app import build_app
from solidus.research_items.ports.facade import DocumentRefused

DOCUMENTS = "/api/companies/MINI/documents"


def client_of(documents):
    return TestClient(build_app(operations_with(documents=documents), allowed_hosts=("testserver",)))


def test_a_refused_read_is_a_422_with_every_reason():
    documents = RecordingOperations()
    documents.failure = DocumentRefused(["first reason", "second reason"])

    response = client_of(documents).get(f"{DOCUMENTS}/lines", params={"path": "MINI/a.md"})

    assert response.status_code == 422
    assert response.json() == {"error": "first reason; second reason", "reasons": ["first reason", "second reason"]}


def test_each_route_declares_its_answer():
    documents = RecordingOperations()
    client = client_of(documents)

    assert client.get(DOCUMENTS).status_code == 200
    assert client.get(f"{DOCUMENTS}/search", params={"query": "debt"}).status_code == 200
    assert client.get(f"{DOCUMENTS}/lines", params={"path": "MINI/a.md"}).status_code == 200
    assert documents.calls == [
        ("list_documents", {"company": "MINI", "kind": None, "limit": 50, "offset": 0}),
        ("search_documents", {"company": "MINI", "query": "debt", "kind": None, "path": None,
                              "limit": 20, "offset": 0}),
        ("read_document", {"company": "MINI", "path": "MINI/a.md", "from_line": 1, "to_line": None}),
    ]
    paths = client.get("/openapi.json").json()["paths"]
    schemas = [paths[f"/api/companies/{{ticker}}/documents{end}"]["get"]["responses"]["200"]["content"]
               ["application/json"]["schema"] for end in ("", "/search", "/lines")]
    assert [schema["$ref"].rsplit("/", 1)[1] for schema in schemas] == [
        "DocumentList", "DocumentPassages", "DocumentLines"]
