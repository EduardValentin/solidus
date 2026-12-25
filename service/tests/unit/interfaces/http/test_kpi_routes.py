from fastapi.testclient import TestClient

from fakes import RecordingOperations, operations_with
from fakes.operations import KPI_ANSWERS
from solidus.interfaces.http.app import build_app
from solidus.kpis.ports.facade import KpiRefused

KPIS = "/api/companies/MINI/kpis"
DEFINITION = {"label": "Stores opened", "meaning": "Counts new stores.", "unit": "count", "period_type": "Q",
              "where_reported": "press_release"}
VALUE = {"period": "FY2026 Q4", "number_as_written": "12", "scale": "units", "document": "MINI/a.md",
         "passage": "12 stores"}


def client_of(kpis):
    return TestClient(build_app(operations_with(kpis=kpis), allowed_hosts=("testserver",)))


def test_each_route_passes_its_arguments_to_the_operation():
    kpis = RecordingOperations()
    client = client_of(kpis)

    answers = [client.put(f"{KPIS}/stores", json=DEFINITION), client.post(f"{KPIS}/stores/values", json=VALUE),
               client.get(KPIS)]

    assert [response.status_code for response in answers] == [200, 200, 200]
    assert kpis.calls == [
        ("define_kpi", {"company": "MINI", "name": "stores", **DEFINITION}),
        ("record_kpi_value", {"company": "MINI", "name": "stores", **VALUE, "scale_passage": None}),
        ("list_kpis", {"company": "MINI", "limit": 50, "offset": 0}),
    ]


def test_reading_by_rule_returns_what_was_and_was_not_read():
    kpis = RecordingOperations()

    response = client_of(kpis).post(f"{KPIS}/read-by-rule")

    assert response.status_code == 200
    assert response.json() == KPI_ANSWERS["read_kpis_by_rule"]
    assert kpis.calls == [("read_kpis_by_rule", {"company": "MINI"})]


def test_a_refused_kpi_is_a_422_with_every_reason():
    kpis = RecordingOperations()
    kpis.failure = KpiRefused(["first reason", "second reason"])

    response = client_of(kpis).put(f"{KPIS}/stores", json=DEFINITION)

    assert response.status_code == 422
    assert response.json() == {"error": "first reason; second reason", "reasons": ["first reason", "second reason"]}


def test_each_route_declares_its_answer():
    paths = client_of(RecordingOperations()).get("/openapi.json").json()["paths"]
    declared = {
        ("put", "/api/companies/{ticker}/kpis/{name}"): "KpiDefinitionAnswer",
        ("post", "/api/companies/{ticker}/kpis/{name}/values"): "RecordedKpiValue",
        ("get", "/api/companies/{ticker}/kpis"): "KpiList",
        ("post", "/api/companies/{ticker}/kpis/read-by-rule"): "KpisReadByRule",
    }

    answered = {
        (method, path): paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        for method, path in declared
    }

    assert answered == {key: f"#/components/schemas/{name}" for key, name in declared.items()}
