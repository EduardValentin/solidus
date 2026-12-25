import json
from pathlib import Path

import pytest

from solidus.app.__main__ import main
from solidus.app.config import PLACEHOLDER_USER_AGENT

COMPOSE_FILE = Path(__file__).parents[4] / "compose.yaml"
TOOL_FILE = COMPOSE_FILE.with_name(".mcp.json")


@pytest.fixture(autouse=True)
def worker_never_runs(monkeypatch):
    def run_worker(*arguments, **options):
        raise AssertionError("the worker ran although its configuration is incomplete")

    monkeypatch.setattr("solidus.interfaces.worker.facade.run_worker", run_worker)
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "stand-in-token")


def test_worker_mode_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", "Research Bot research@example.org")
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "RESEARCH_DATABASE_URL" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_worker_mode_refuses_to_start_without_a_real_user_agent(monkeypatch, capsys):
    monkeypatch.setenv("SR_SEC_USER_AGENT", PLACEHOLDER_USER_AGENT)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "SR_SEC_USER_AGENT" in captured.err
    assert len(captured.err.strip().splitlines()) == 1


def test_the_worker_mode_refuses_a_billed_key(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "ANTHROPIC_API_KEY is set" in captured.err
    assert "sk-not-a-real-key" not in captured.err
    assert len(captured.err.strip().splitlines()) == 1


@pytest.mark.parametrize("auth, reason", [
    ("subscription", "RESEARCH_AGENT_AUTH is subscription but CLAUDE_CODE_OAUTH_TOKEN is not set; "
                     "create one with claude setup-token"),
    ("api_key", "RESEARCH_AGENT_AUTH is api_key but ANTHROPIC_API_KEY is not set"),
])
def test_a_worker_without_its_credential_is_refused(monkeypatch, capsys, auth, reason):
    monkeypatch.setenv("RESEARCH_AGENT_AUTH", auth)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["worker"]) == 2
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", f"research-data cannot start: {reason}\n")


def test_a_worker_with_an_unknown_agent_runtime_is_refused(monkeypatch, capsys):
    monkeypatch.setenv("RESEARCH_AGENT_RUNTIME", "other")
    assert main(["worker"]) == 2
    assert capsys.readouterr().err == "research-data cannot start: RESEARCH_AGENT_RUNTIME must be claude_sdk\n"


def test_compose_starts_one_worker_of_the_service_image():
    assert COMPOSE_FILE.read_text().count('command: ["worker"]') == 1


def test_the_tool_file_names_the_local_endpoint():
    servers = json.loads(TOOL_FILE.read_text())["mcpServers"]
    assert servers == {"research-data": {"type": "http", "url": "http://localhost:8321/mcp"}}
