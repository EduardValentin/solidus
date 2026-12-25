import json

from solidus.app.__main__ import main


def test_the_description_is_printed_without_a_database(monkeypatch, capsys):
    for name in ("RESEARCH_DATABASE_URL", "SR_SEC_USER_AGENT", "RESEARCH_FRONTEND_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("APP_BASE_PATH", "/investing-research")

    assert main(["openapi"]) == 0

    captured = capsys.readouterr()
    document = json.loads(captured.out)
    assert captured.out == json.dumps(document, indent=2) + "\n"
    assert captured.err == ""
    assert {"/api/health", "/api/companies", "/api/jobs/{id}"} <= document["paths"].keys()
