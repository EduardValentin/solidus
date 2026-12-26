from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from fakes import FakeProseCheck, InMemoryProjectionStore, InMemoryStorage, operations_with
from port_contracts.projection_store import ALFA, projection, save
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company, LineItemValue
from solidus.projections.usecases.facade import ProjectionService

ROUTES = (
    ("put", "/api/companies/{ticker}/projection"),
    ("put", "/api/companies/{ticker}/projection/cases/{case}/values"),
    ("put", "/api/companies/{ticker}/projection/reasoning"),
    ("post", "/api/companies/{ticker}/projection/settle"),
    ("get", "/api/companies/{ticker}/projection"),
)
OTHER_ANSWERS = (
    ("/api/companies/{ticker}/projection/tracking", "ProjectionTrackingAnswer"),
    ("/api/projections", "ProjectionListAnswer"),
)


def client_of(service):
    return TestClient(build_app(operations_with(projections=service), allowed_hosts=("testserver",)))


def test_each_route_declares_its_answer():
    document = client_of(None).get("/openapi.json").json()

    for method, path in ROUTES:
        schema = document["paths"][path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ProjectionAnswer"}, path
    for path, model in OTHER_ANSWERS:
        schema = document["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema == {"$ref": f"#/components/schemas/{model}"}, path


def service_of_alfa():
    storage = InMemoryStorage()
    store = storage.open()
    store.upsert_company(Company(ALFA, "0000000001", "Alfa Corp", "1231"), datetime(2026, 12, 20, tzinfo=UTC))
    store.mark_loaded(ALFA, datetime(2026, 12, 20, tzinfo=UTC))
    store.set_price(ALFA, date(2026, 12, 19), 50.0, "test")
    store.replace_values(ALFA, [
        LineItemValue("revenue", "FY", 2027, None, date(2027, 12, 31), 1000.0, "resolved", None, ""),
        LineItemValue("revenue", "TTM", 2028, 2, date(2028, 6, 30), 1500.0, "resolved", None, ""),
    ])
    held = InMemoryProjectionStore()
    save(held, projection(cases=("bull", "base")))
    return ProjectionService(held, storage, FigureService(storage, store_figure_sources), lambda: datetime.now(UTC),
                             FakeProseCheck())


def test_the_declared_answer_keeps_every_field_of_a_projection():
    service = service_of_alfa()

    response = client_of(service).get(f"/api/companies/{ALFA}/projection")

    assert (response.status_code, response.json()) == (200, service.read_projection(company=ALFA))


def test_the_declared_answer_keeps_every_field_of_a_tracking():
    service = service_of_alfa()
    expected = service.read_projection_tracking(company=ALFA)

    response = client_of(service).get(f"/api/companies/{ALFA}/projection/tracking")

    assert expected["cases"][0]["assumptions"][0]["in_progress"]["in_progress"] is True
    assert (response.status_code, response.json()) == (200, expected)


def test_the_declared_answer_keeps_every_field_of_the_list():
    service = service_of_alfa()

    response = client_of(service).get("/api/projections", params={"status": "on_track"})

    assert (response.status_code, response.json()) == (200, service.list_projections(
        query=None, case=None, status="on_track", min_return_pct=None, limit=50, offset=0))
    assert response.json()["total"] == 1


def test_an_unknown_status_answers_422_naming_the_four():
    response = client_of(service_of_alfa()).get("/api/projections?status=late")

    assert (response.status_code, response.json()["reasons"]) == (
        422, ["late is not a status; use one of ahead, on_track, behind, no_data"])
