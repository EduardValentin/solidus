import json

import pytest
from fastapi.testclient import TestClient

from fakes import operations_with, RecordingOperations, seeded_panels
from solidus.interfaces.http.app import build_app
from solidus.panels.ports.facade import PanelNotFound, PanelRefused, StoredPanel

PANELS = "/api/companies/ALFA/panels"
TEMPLATES = "/api/layout-templates"
PAYLOAD = {"key": "sales", "type": "line", "title": "Sales",
           "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]}


def client_of(panels) -> TestClient:
    return TestClient(build_app(operations_with(panels=panels), allowed_hosts=("testserver",)))


def as_json(answer: dict) -> dict:
    return json.loads(json.dumps(answer))


@pytest.mark.parametrize("method, path, options, operation, arguments", [
    ("get", "/api/companies/ALFA/layout", {}, "company_layout", {"ticker": "ALFA", "limit": 100, "offset": 0}),
    ("get", "/api/companies/ALFA/layout/lines", {}, "list_panel_lines", {"ticker": "ALFA", "limit": 1000}),
    ("get", f"{PANELS}/7/data", {}, "panel_data",
     {"ticker": "ALFA", "panel_id": 7, "period_type": "FY", "limit": 40}),
    ("post", PANELS, {"json": PAYLOAD}, "save_panel", {"ticker": "ALFA", "panel": PAYLOAD}),
    ("put", f"{PANELS}/7", {"json": PAYLOAD}, "replace_panel", {"ticker": "ALFA", "panel_id": 7, "panel": PAYLOAD}),
    ("delete", f"{PANELS}/7", {}, "remove_panel", {"ticker": "ALFA", "panel_id": 7}),
    ("put", "/api/companies/ALFA/layout", {"json": {"panels": [{"panel_id": 7, "level": "trend"}]}},
     "arrange_layout", {"ticker": "ALFA", "order": None, "panels": [{"panel_id": 7, "level": "trend"}],
                        "reset": False}),
    ("put", "/api/companies/ALFA/layout", {"json": {"order": [7, 3], "reset": True}},
     "arrange_layout", {"ticker": "ALFA", "order": [7, 3], "panels": None, "reset": True}),
])
def test_a_route_passes_its_arguments_and_answers_a_missing_panel_with_404(
        method, path, options, operation, arguments):
    operations = RecordingOperations()
    operations.failure = PanelNotFound("no panel 7")

    response = getattr(client_of(operations), method)(path, **options)

    assert (response.status_code, response.json()) == (404, {"error": "no panel 7"})
    assert operations.calls == [(operation, arguments)]


def test_a_refused_panel_is_a_422_with_every_reason():
    _, service = seeded_panels("ALFA")
    payload = PAYLOAD | {"title": "", "series": [{"key": "a", "figure": {"source": "metric", "name": "nothing"}}]}

    response = client_of(service).post(PANELS, json=payload)

    reasons = ["the title must have 1 to 80 characters", "series a: ALFA has no metric figure named nothing"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


def test_an_arrangement_answers_with_the_layout():
    _, service = seeded_panels("ALFA")
    client = client_of(service)
    first = client.get("/api/companies/ALFA/layout").json()["panels"][0]

    response = client.put("/api/companies/ALFA/layout",
                          json={"panels": [{"panel_id": first["id"], "level": "all_data"}]})

    assert response.status_code == 200
    assert response.json() == client.get("/api/companies/ALFA/layout").json()
    assert response.json()["panels"][0]["level"] == "all_data"


def test_a_refused_arrangement_is_a_422_with_every_reason():
    _, service = seeded_panels("ALFA")
    entries = [{"panel_id": 1, "level": "huge"}, {"panel_id": 999, "level": "trend"}]

    response = client_of(service).put("/api/companies/ALFA/layout", json={"panels": entries})

    reasons = ["panel revenue_and_margins: level must be one of glance, trend, all_data", "panel 999 is not on ALFA's page"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


def test_an_unknown_tab_is_refused_with_the_tabs_there_are():
    _, service = seeded_panels("ALFA")
    client = client_of(service)

    saved = client.post(PANELS, json=PAYLOAD | {"tab": "charts"})
    moved = client.put("/api/companies/ALFA/layout", json={"panels": [{"panel_id": 1, "tab": "charts"}]})

    reason = "tab must be one of overview, growth-returns, cash-debt, sales-mix, statements, peers, insiders"
    assert (saved.status_code, saved.json()["reasons"]) == (422, [reason])
    assert (moved.status_code, moved.json()["reasons"]) == (422, [f"panel revenue_and_margins: {reason}"])


def test_an_order_answers_with_the_layout_in_that_order():
    _, service = seeded_panels("ALFA")
    client = client_of(service)
    first, second, *rest = [each["id"] for each in client.get("/api/companies/ALFA/layout").json()["panels"]]

    response = client.put("/api/companies/ALFA/layout", json={
        "order": [*rest, first], "panels": [{"panel_id": second, "hidden": True, "level": "all_data"}]})

    assert response.status_code == 200
    layout = response.json()
    assert layout == client.get("/api/companies/ALFA/layout").json()
    assert [each["id"] for each in layout["panels"]] == [*rest, first]
    assert [(each["id"], each["level"]) for each in layout["hidden"]] == [(second, "all_data")]
    assert [each["id"] for each in layout["defaults"]] == [first, second, *rest]


def test_a_refused_order_is_a_422_with_every_reason():
    _, service = seeded_panels("ALFA")

    response = client_of(service).put("/api/companies/ALFA/layout", json={
        "order": [2, 2, 999], "panels": [{"panel_id": 1, "level": "huge", "title": ""}]})

    reasons = ["panel revenue_and_margins: level must be one of glance, trend, all_data",
               "panel revenue_and_margins: the title must have 1 to 80 characters",
               "the order names the same panel twice: 2", "panel 999 is not on ALFA's page"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}


@pytest.mark.parametrize("number", [True, "2", 2.0])
def test_an_order_takes_whole_numbers_only(number):
    operations = RecordingOperations()

    response = client_of(operations).put("/api/companies/ALFA/layout", json={"order": [number]})

    assert (response.status_code, operations.calls) == (422, [])


def test_each_route_declares_its_answer():
    document = client_of(RecordingOperations()).get("/openapi.json").json()
    declared = {
        operation["operationId"].split("_api_")[0]: operation["responses"]["200"]["content"]["application/json"]["schema"]
        for methods in document["paths"].values() for operation in methods.values()
        if "application/json" in operation["responses"]["200"].get("content", {})
    }

    assert {name: declared[name]["$ref"].rsplit("/", 1)[1] for name in
            ("company_layout", "list_panel_lines", "panel_data", "save_panel", "replace_panel", "remove_panel", "arrange_layout")} == {
        "company_layout": "LayoutAnswer", "list_panel_lines": "PanelLinesAnswer", "panel_data": "PanelDataAnswer", "save_panel": "PanelAnswer",
        "replace_panel": "PanelAnswer", "remove_panel": "RemovedAnswer", "arrange_layout": "LayoutAnswer",
    }


def test_the_declared_answers_keep_every_field_the_service_returns():
    _, service = seeded_panels("ALFA")
    client = client_of(service)

    saved = client.post(PANELS, json=PAYLOAD).json()
    assert saved == as_json(service.save_panel(ticker="ALFA", panel=PAYLOAD))
    replaced = client.put(f"{PANELS}/{saved['id']}", json=PAYLOAD | {"title": "Turnover"}).json()
    layout = client.get("/api/companies/ALFA/layout").json()

    assert replaced == saved | {"title": "Turnover"}
    assert layout == as_json(service.company_layout(ticker="ALFA", limit=100, offset=0))
    assert client.get("/api/companies/ALFA/layout/lines").json() == as_json(
        service.list_panel_lines(ticker="ALFA", limit=1000))
    for panel in layout["panels"]:
        data = client.get(f"/api/companies/ALFA/panels/{panel['id']}/data").json()
        assert data == as_json(service.panel_data(ticker="ALFA", panel_id=panel["id"], period_type="FY", limit=40))
    assert client.delete(f"{PANELS}/{saved['id']}").json() == {"panel_id": saved["id"], "removed": True}


def test_a_broken_panel_is_answered_as_it_is_stored():
    store, service = seeded_panels("ALFA")
    store.put(StoredPanel(99, None, "ALFA", "old", 1, "all_data", "overview",
                          {"type": "pie", "title": "Old", "series": "gone", "colour": "red"}))
    client = client_of(service)

    layout = client.get("/api/companies/ALFA/layout").json()

    assert layout == as_json(service.company_layout(ticker="ALFA", limit=100, offset=0))
    broken = next(each for each in layout["panels"] if each["id"] == 99)
    assert (broken["type"], broken["series"], broken["colour"]) == ("pie", "gone", "red")
    assert "pie is not a panel type" in broken["broken"]
    data = client.get("/api/companies/ALFA/panels/99/data").json()
    assert data == as_json(service.panel_data(ticker="ALFA", panel_id=99, period_type="FY", limit=40))


@pytest.mark.parametrize("method, path, options, operation, arguments", [
    ("get", TEMPLATES, {}, "list_layout_templates", {"limit": 50, "offset": 0}),
    ("get", f"{TEMPLATES}/3", {}, "layout_template", {"template_id": 3}),
    ("post", TEMPLATES, {"json": {"name": "Retail"}}, "create_layout_template", {"name": "Retail", "copy_of": None}),
    ("put", f"{TEMPLATES}/3", {"json": {"is_default": True}}, "update_layout_template",
     {"template_id": 3, "name": None, "is_default": True, "order": None, "panels": None}),
    ("delete", f"{TEMPLATES}/3", {}, "delete_layout_template", {"template_id": 3}),
    ("put", "/api/companies/ALFA/layout-template", {"json": {"template_id": 3}}, "choose_layout_template",
     {"ticker": "ALFA", "template_id": 3}),
    ("post", "/api/companies/ALFA/layout/save-as-template", {"json": {"name": "Retail"}}, "save_layout_as_template",
     {"ticker": "ALFA", "name": "Retail"}),
])
def test_a_template_route_passes_its_arguments_and_answers_a_missing_template_with_404(
        method, path, options, operation, arguments):
    operations = RecordingOperations()
    operations.failure = PanelNotFound("no layout template 3")

    response = getattr(client_of(operations), method)(path, **options)

    assert (response.status_code, response.json()) == (404, {"error": "no layout template 3"})
    assert operations.calls == [(operation, arguments)]


@pytest.mark.parametrize("number", [True, "2", 2.0])
def test_a_template_order_takes_whole_numbers_only(number):
    operations = RecordingOperations()

    response = client_of(operations).put(f"{TEMPLATES}/3", json={"order": [number]})

    assert (response.status_code, operations.calls) == (422, [])


def test_each_template_route_declares_its_answer():
    document = client_of(RecordingOperations()).get("/openapi.json").json()
    declared = {
        operation["operationId"].split("_api_")[0]:
            operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[1]
        for path, methods in document["paths"].items() if "layout-template" in path or "as-template" in path
        for operation in methods.values()
    }

    assert declared == {
        "list_layout_templates": "TemplateListAnswer", "layout_template": "TemplateAnswer",
        "create_layout_template": "CreatedTemplateAnswer", "update_layout_template": "TemplateAnswer",
        "delete_layout_template": "DeletedTemplateAnswer", "choose_layout_template": "LayoutAnswer",
        "save_layout_as_template": "SavedTemplateAnswer",
    }


def test_the_declared_template_answers_keep_every_field_the_service_returns():
    _, service = seeded_panels("ALFA")
    client = client_of(service)

    created = client.post(TEMPLATES, json={"name": "Retail", "copy_of": 1}).json()
    template = f"{TEMPLATES}/{created['id']}"

    assert created == as_json(service.layout_template(template_id=created["id"])) | {"created": True}
    assert client.get(template).json() == as_json(service.layout_template(template_id=created["id"]))
    assert client.get(TEMPLATES).json() == as_json(service.list_layout_templates(limit=50, offset=0))
    assert client.put(template, json={"name": "Shops"}).json()["name"] == "Shops"
    chosen = client.put("/api/companies/ALFA/layout-template", json={"template_id": created["id"]}).json()
    assert chosen == client.get("/api/companies/ALFA/layout").json()
    saved = client.post("/api/companies/ALFA/layout/save-as-template", json={"name": "Saved"}).json()
    assert saved == as_json(service.layout_template(template_id=saved["id"])) | {"not_copied": []}
    assert client.delete(template).json() == {
        "template_id": created["id"], "deleted": True, "companies_returned_to_default": ["ALFA"]}


def test_a_refused_template_change_is_a_422_with_every_reason():
    _, service = seeded_panels("ALFA")

    response = client_of(service).put(f"{TEMPLATES}/1", json={"name": "Retail", "is_default": False})

    reasons = ["Standard is the service's own template and cannot be renamed or deleted; "
               "copy it under another name instead",
               "a default layout template is needed; mark another template as the default instead of unmarking this one"]
    assert response.status_code == 422
    assert response.json() == {"error": "; ".join(reasons), "reasons": reasons}
