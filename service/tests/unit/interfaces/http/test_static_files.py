import pytest
from fastapi.testclient import TestClient

from fakes import operations_with
from solidus.interfaces.http.app import build_app

HOSTS = ("testserver",)
INDEX = '<!doctype html><html><head><base href="/"><title>Solidus</title></head><body></body></html>'
SCRIPT = "console.log('app')"


@pytest.fixture
def frontend(tmp_path):
    built = tmp_path / "dist"
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text(INDEX)
    (built / "assets" / "app.js").write_text(SCRIPT)
    (tmp_path / "secret.txt").write_text("not for the web")
    return built


def client_of(frontend_dir, base_path=""):
    return TestClient(build_app(operations_with(), allowed_hosts=HOSTS, base_path=base_path,
                                frontend_dir=frontend_dir), follow_redirects=False)


@pytest.mark.parametrize("path", ["/", "/index.html", "/companies/NKE", "/apiary", "/assets/gone.js"])
def test_a_client_side_route_answers_the_index_page(frontend, path):
    response = client_of(frontend).get(path)

    assert (response.status_code, response.text) == (200, INDEX)
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("path", [
    "/investing-research", "/investing-research/", "/investing-research/index.html",
    "/investing-research/companies/NKE",
])
def test_the_base_tag_carries_the_base_path(frontend, path):
    response = client_of(frontend, "/investing-research").get(path)

    assert response.status_code == 200
    assert response.text == INDEX.replace('<base href="/">', '<base href="/investing-research/">')


@pytest.mark.parametrize("base_path", ["", "/investing-research"])
def test_a_built_file_is_served_as_it_is(frontend, base_path):
    response = client_of(frontend, base_path).get(f"{base_path}/assets/app.js")

    assert (response.status_code, response.text) == (200, SCRIPT)
    assert "javascript" in response.headers["content-type"]


@pytest.mark.parametrize("path", ["/%2E%2E/secret.txt", "/assets/%2E%2E/%2E%2E/secret.txt", "/a%00b"])
def test_a_path_outside_the_folder_serves_no_file(frontend, path):
    response = client_of(frontend).get(path)

    assert (response.status_code, response.text) == (200, INDEX)


@pytest.mark.parametrize("base_path", ["", "/investing-research"])
@pytest.mark.parametrize("path", ["/api", "/api/nothing", "/mcp", "/mcp/nothing"])
def test_an_unknown_api_route_is_still_a_404(frontend, base_path, path):
    response = client_of(frontend, base_path).get(f"{base_path}{path}")

    assert (response.status_code, response.json()) == (404, {"detail": "Not Found"})


def test_the_api_still_answers_beside_the_frontend(frontend):
    assert client_of(frontend).get("/api/health").json() == {"status": "ok"}


def test_the_frontend_is_not_part_of_the_description(frontend):
    paths = client_of(frontend).get("/openapi.json").json()["paths"]

    assert [path for path in paths if not path.startswith("/api/")] == []


def test_no_frontend_is_served_when_no_folder_is_given():
    client = client_of(None)

    assert client.get("/").status_code == 404
    assert client.get("/companies/NKE").status_code == 404
