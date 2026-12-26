import logging

import pytest
from fastapi.testclient import TestClient

from fakes import operations_with, RecordingRunScope
from solidus.app.__main__ import main


@pytest.fixture(autouse=True)
def nothing_is_served(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "RESEARCH_AGENT_AUTH", "APP_BASE_PATH", "RESEARCH_FRONTEND_DIR"):
        monkeypatch.delenv(name, raising=False)

    def served(*arguments, **options):
        raise AssertionError("the service served although it could not start")

    monkeypatch.setattr("uvicorn.run", served)


def refusal(capsys):
    captured = capsys.readouterr()
    assert captured.out == ""
    [line] = captured.err.strip().splitlines()
    return line


def test_the_api_mode_refuses_a_billed_key(monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    assert main(["api"]) == 2
    line = refusal(capsys)
    assert line.startswith("research-data cannot start: RESEARCH_AGENT_AUTH is subscription")
    assert "sk-not-a-real-key" not in line


@pytest.mark.parametrize("setting, value", [("APP_BASE_PATH", "no-slash"), ("RESEARCH_AGENT_AUTH", "oauth")])
def test_the_api_mode_refuses_a_setting_it_cannot_use(monkeypatch, capsys, setting, value):
    monkeypatch.setenv(setting, value)
    assert main(["api"]) == 2
    assert refusal(capsys).startswith(f"research-data cannot start: {setting} must be")


def test_the_api_mode_migrates_before_it_serves(monkeypatch, caplog):
    steps = []

    def migrate_database():
        steps.append("migrated")
        return ["0001_first.sql", "0002_second.sql"]

    monkeypatch.setattr("solidus.app.__main__.build_operations", operations_with)
    monkeypatch.setattr("solidus.app.__main__.build_run_scope", RecordingRunScope)
    monkeypatch.setattr("solidus.app.__main__.migrate_database", migrate_database)
    monkeypatch.setattr("uvicorn.run", lambda app, **options: steps.append("served"))
    with caplog.at_level(logging.INFO):
        assert main(["api"]) == 0
    assert steps == ["migrated", "served"]
    assert [line for line in caplog.messages if line.startswith("applied ")] == [
        "applied 0001_first.sql", "applied 0002_second.sql"]


def test_the_api_mode_starts_without_the_claude_token(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "")
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Stand In stand-in@example.com")
    monkeypatch.setenv("RESEARCH_DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    monkeypatch.setattr("solidus.app.__main__.migrate_database", lambda: [])
    served = []
    monkeypatch.setattr("uvicorn.run", lambda app, **options: served.append(app))
    assert main(["api"]) == 0
    assert served


def test_a_failed_migration_serves_nothing(monkeypatch):
    def migrate_database():
        raise RuntimeError("the migration failed")

    monkeypatch.setattr("solidus.app.__main__.build_operations", operations_with)
    monkeypatch.setattr("solidus.app.__main__.build_run_scope", RecordingRunScope)
    monkeypatch.setattr("solidus.app.__main__.migrate_database", migrate_database)
    with pytest.raises(RuntimeError, match="the migration failed"):
        main(["api"])


def test_the_api_mode_serves_the_frontend_its_setting_names(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html><p>built</p>")
    monkeypatch.setenv("RESEARCH_FRONTEND_DIR", str(tmp_path))
    apps = []
    monkeypatch.setattr("solidus.app.__main__.build_operations", operations_with)
    monkeypatch.setattr("solidus.app.__main__.build_run_scope", RecordingRunScope)
    monkeypatch.setattr("solidus.app.__main__.migrate_database", lambda: [])
    monkeypatch.setattr("uvicorn.run", lambda app, **options: apps.append(app))

    assert main(["api"]) == 0

    response = TestClient(apps[0], base_url="http://localhost").get("/")
    assert response.text == "<!doctype html><p>built</p>"
