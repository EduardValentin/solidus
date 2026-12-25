from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from fakes import InMemoryProjectionStore, InMemoryStorage, operations_with
from port_contracts.projection_store import ALFA, projection, save
from solidus.figure_addresses.usecases.facade import FigureService, store_figure_sources
from solidus.interfaces.http.app import build_app
from solidus.kernel.facade import Company
from solidus.projections.usecases.facade import ProjectionService

ROUTES = (
    ("put", "/api/companies/{ticker}/projection"),
    ("put", "/api/companies/{ticker}/projection/cases/{case}/values"),
    ("post", "/api/companies/{ticker}/projection/settle"),
    ("get", "/api/companies/{ticker}/projection"),
)


def client_of(service):
    return TestClient(build_app(operations_with(projections=service), allowed_hosts=("testserver",)))


def test_each_route_declares_its_answer():
    document = client_of(None).get("/openapi.json").json()

    for method, path in ROUTES:
        schema = document["paths"][path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ProjectionAnswer"}, path


def test_the_declared_answer_keeps_every_field_of_a_projection():
    storage = InMemoryStorage()
    store = storage.open()
    store.upsert_company(Company(ALFA, "0000000001", "Alfa Corp", "1231"), datetime(2026, 12, 20, tzinfo=UTC))
    store.mark_loaded(ALFA, datetime(2026, 12, 20, tzinfo=UTC))
    store.set_price(ALFA, date(2026, 12, 19), 50.0, "test")
    held = InMemoryProjectionStore()
    save(held, projection(cases=("bull", "base")))
    service = ProjectionService(held, storage, FigureService(storage, store_figure_sources), lambda: datetime.now(UTC))

    response = client_of(service).get(f"/api/companies/{ALFA}/projection")

    assert (response.status_code, response.json()) == (200, service.read_projection(company=ALFA))
