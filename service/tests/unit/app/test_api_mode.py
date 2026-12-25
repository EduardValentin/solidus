import pytest

from solidus.app.__main__ import main


@pytest.fixture(autouse=True)
def nothing_is_served(monkeypatch):
    def served(*arguments, **options):
        raise AssertionError("the service served although it could not start")

    monkeypatch.setattr("uvicorn.run", served)


def refusal(capsys):
    captured = capsys.readouterr()
    assert captured.out == ""
    [line] = captured.err.strip().splitlines()
    return line


def test_the_api_mode_refuses_a_billed_key(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_AGENT_AUTH", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-not-a-real-key")
    assert main(["api"]) == 2
    line = refusal(capsys)
    assert line.startswith("research-data cannot start: RESEARCH_AGENT_AUTH is subscription")
    assert "sk-not-a-real-key" not in line


@pytest.mark.parametrize("setting, value", [("APP_BASE_PATH", "no-slash"), ("RESEARCH_AGENT_AUTH", "oauth")])
def test_the_api_mode_refuses_a_setting_it_cannot_use(monkeypatch, capsys, setting, value):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv(setting, value)
    assert main(["api"]) == 2
    assert refusal(capsys).startswith(f"research-data cannot start: {setting} must be")
