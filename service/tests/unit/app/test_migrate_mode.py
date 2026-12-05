from solidus.app.__main__ import main


def test_the_usage_line_names_the_four_modes(capsys):
    assert main([]) == 2
    assert capsys.readouterr().err.strip() == "usage: python -m solidus.app {mcp|api|worker|migrate}"


def test_migrate_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["migrate"]) == 2
    assert "RESEARCH_DATABASE_URL" in capsys.readouterr().err
