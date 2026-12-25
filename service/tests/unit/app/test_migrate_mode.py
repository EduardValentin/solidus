from solidus.app.__main__ import main


USAGE = "usage: python -m solidus.app {api|worker|migrate|openapi}"


def test_the_usage_line_names_every_mode(capsys):
    assert main([]) == 2
    assert capsys.readouterr().err.strip() == USAGE


def test_the_mcp_mode_is_refused(capsys):
    assert main(["mcp"]) == 2
    assert capsys.readouterr().err.strip() == USAGE


def test_migrate_refuses_to_start_without_a_database_address(monkeypatch, capsys):
    monkeypatch.delenv("RESEARCH_DATABASE_URL", raising=False)
    assert main(["migrate"]) == 2
    assert "RESEARCH_DATABASE_URL" in capsys.readouterr().err
