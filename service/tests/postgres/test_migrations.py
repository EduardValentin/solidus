from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime

import psycopg
import pytest

from solidus.app.__main__ import main
from solidus.panels.usecases.standard_panels import STANDARD_PANELS
from solidus.storage.postgres.connection import connect
from solidus.storage.postgres.migrate import MIGRATIONS, applied, migrate, migration_names, pending

pytestmark = pytest.mark.postgres

TABLES = {"company", "peer_link", "year_end_change", "filing", "fact", "filed_row", "calculation_parent",
          "segment_figure", "mapping",
          "not_reported_declaration",
          "no_breakdown_declaration", "breakdown", "breakdown_figure", "line_item_value", "metric_value",
          "check_result", "insider_transaction", "document", "text_figure", "price", "split", "job", "layout_template", "panel", "company_layout", "panel_override", "seeded_panel",
          "section", "judgment", "projection_tree", "projection_node", "projection_value", "projected_year",
          "run", "run_event", "kpi", "kpi_value", "run_step", "thread_message", "schema_migrations"}
VIEWS = {"income_statement", "balance_sheet", "cash_flow", "quarters"}
STANDARD_KEYS = {
    "tile_revenue", "tile_operating_margin", "tile_roic", "tile_fcf", "revenue_and_margins", "returns", "growth",
    "free_cash_flow", "cash_spent", "debt", "revenue_by_segment", "revenue_by_region", "revenue_by_product",
    "revenue_by_channel", "per_share", "income_statement", "balance_sheet", "cash_flow", "returns_table",
    "compound_growth", "cash_spent_table", "quarterly_results", "latest_quarter", "income_statement_as_presented",
    "balance_sheet_as_presented", "cash_flow_as_presented", "peer_growth", "peer_margins", "peer_returns",
    "insider_transactions",
}


@pytest.fixture
def empty_database(database_url):
    with connect(database_url) as opened:
        opened.execute("DROP SCHEMA public CASCADE")
        opened.execute("CREATE SCHEMA public")
        yield opened
        opened.execute("DROP SCHEMA public CASCADE")
        opened.execute("CREATE SCHEMA public")
        migrate(opened)


def relations(connection, kind):
    found = connection.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = %s", (kind,))
    return {name for (name,) in found}


def test_an_empty_database_gets_every_table(empty_database):
    assert migrate(empty_database) == migration_names() == [
        "0001_initial.sql", "0002_jobs_and_known_companies.sql", "0003_no_breakdown_declarations.sql",
        "0004_panels.sql", "0005_research_items.sql", "0006_projection_trees.sql",
        "0007_runs.sql", "0008_kpis.sql", "0009_panel_order_and_level.sql",
        "0010_run_steps.sql", "0011_thread_message.sql",
        "0012_panel_tabs.sql", "0013_projection_reasoning.sql",
        "0014_drop_ten_assumption_projections.sql",
        "0015_year_end_changes.sql"]
    assert relations(empty_database, "BASE TABLE") == TABLES
    assert relations(empty_database, "VIEW") == VIEWS
    assert applied(empty_database) == migration_names()


def test_applying_twice_changes_nothing(empty_database):
    migrate(empty_database)
    assert migrate(empty_database) == [] and pending(empty_database) == []
    assert empty_database.execute("SELECT count(*) FROM schema_migrations").fetchall() == [(15,)]


def test_two_migrations_started_together_apply_each_file_once(empty_database, database_url):
    def run():
        with connect(database_url) as opened:
            return migrate(opened)

    empty_database.execute("SELECT pg_advisory_lock(2, 0)")
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs = [pool.submit(run), pool.submit(run)]
        try:
            finished, _ = wait(runs, timeout=0.5)
            assert not finished
        finally:
            empty_database.execute("SELECT pg_advisory_unlock(2, 0)")
        applied_by_each = sorted((each.result(timeout=30) for each in runs), key=len)
    assert applied_by_each == [[], migration_names()]
    assert empty_database.execute("SELECT name FROM schema_migrations").fetchall() == [(name,) for name in migration_names()]


def test_the_standard_template_exists_and_is_the_default(connection):
    found = connection.execute("SELECT name, is_default FROM layout_template").fetchall()
    assert found == [("Standard", True)]
    with pytest.raises(psycopg.errors.UniqueViolation):
        connection.execute("INSERT INTO layout_template (name, is_default) VALUES ('Second', true)")


def test_a_company_has_the_platform_columns_and_no_role(connection):
    found = connection.execute("SELECT column_name FROM information_schema.columns "
                               "WHERE table_schema = 'public' AND table_name = 'company' ORDER BY ordinal_position")
    assert [name for (name,) in found] == ["ticker", "cik", "name", "fiscal_year_end", "collected_at", "favourite",
                                           "loaded_at", "refreshed_at", "sic"]


def standard_panels(connection):
    return connection.execute("SELECT panel.id, panel.key FROM panel JOIN layout_template "
                              "ON layout_template.id = panel.template_id "
                              "WHERE layout_template.name = 'Standard' ORDER BY panel.id").fetchall()


def test_the_migrate_mode_applies_what_is_pending_and_says_so(empty_database, database_url, monkeypatch, capsys):
    monkeypatch.setenv("RESEARCH_DATABASE_URL", database_url)
    assert main(["migrate"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "applied 0001_initial.sql", "applied 0002_jobs_and_known_companies.sql",
        "applied 0003_no_breakdown_declarations.sql", "applied 0004_panels.sql",
        "applied 0005_research_items.sql", "applied 0006_projection_trees.sql", "applied 0007_runs.sql",
        "applied 0008_kpis.sql", "applied 0009_panel_order_and_level.sql",
        "applied 0010_run_steps.sql", "applied 0011_thread_message.sql", "applied 0012_panel_tabs.sql",
        "applied 0013_projection_reasoning.sql",
        "applied 0014_drop_ten_assumption_projections.sql",
        "applied 0015_year_end_changes.sql"]
    seeded = standard_panels(empty_database)
    assert {key for _, key in seeded} == STANDARD_KEYS
    assert main(["migrate"]) == 0
    assert capsys.readouterr().out.splitlines() == ["nothing to apply"]
    assert standard_panels(empty_database) == seeded


def apply_those_before(connection, name):
    connection.execute("CREATE TABLE schema_migrations "
                       "(name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
    for earlier in (each for each in migration_names() if each < name):
        connection.execute(MIGRATIONS.joinpath(earlier).read_text())
        connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (earlier,))


def test_the_second_migration_applies_to_a_database_at_the_first(empty_database):
    apply_those_before(empty_database, "0002_jobs_and_known_companies.sql")
    empty_database.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end, collected_at) "
                           "VALUES ('NKE', '1', 'Nike', '--05-31', %s)", (datetime(2026, 11, 19, tzinfo=UTC),))
    assert migrate(empty_database) == [
        "0002_jobs_and_known_companies.sql", "0003_no_breakdown_declarations.sql", "0004_panels.sql",
        "0005_research_items.sql", "0006_projection_trees.sql", "0007_runs.sql",
        "0008_kpis.sql", "0009_panel_order_and_level.sql", "0010_run_steps.sql", "0011_thread_message.sql",
        "0012_panel_tabs.sql", "0013_projection_reasoning.sql",
        "0014_drop_ten_assumption_projections.sql",
        "0015_year_end_changes.sql"]
    assert empty_database.execute("SELECT ticker, sic FROM company").fetchall() == [("NKE", None)]
    assert migrate(empty_database) == []


def test_the_ten_assumption_tables_are_dropped(empty_database):
    apply_those_before(empty_database, "0014_drop_ten_assumption_projections.sql")
    assert {"projection_case", "projection_year"} <= relations(empty_database, "BASE TABLE")

    assert migrate(empty_database) == ["0014_drop_ten_assumption_projections.sql", "0015_year_end_changes.sql"]

    assert relations(empty_database, "BASE TABLE").isdisjoint({"projection_case", "projection_year"})


@pytest.mark.parametrize("ticker, peer", [("NKE", "GHOST"), ("GHOST", "NKE")])
def test_a_peer_link_needs_both_companies(connection, ticker, peer):
    connection.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES ('NKE', '1', 'Nike', '--05-31')")
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        connection.execute("INSERT INTO peer_link (ticker, peer) VALUES (%s, %s)", (ticker, peer))


def test_stored_panels_get_a_place_and_a_level(empty_database):
    apply_those_before(empty_database, "0009_panel_order_and_level.sql")
    empty_database.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES ('NKE', '1', 'Nike', '--05-31')")
    template = empty_database.execute("SELECT id FROM layout_template").fetchone()[0]
    stored = [
        (template, None, "tile_revenue", "figure", 0, 0), (template, None, "revenue_and_margins", "bar_line", 0, 2),
        (template, None, "returns", "line", 6, 2), (template, None, "cash_spent", "bar", 0, 6),
        (template, None, "per_share", "table", 0, 10), (template, None, "income_statement", "built_table", 0, 14),
        (None, "NKE", "lower", "line", 0, 30), (None, "NKE", "right", "line", 6, 22), (None, "NKE", "left", "figure", 0, 22),
    ]
    for template_id, company, key, panel_type, x, y in stored:
        empty_database.execute(
            "INSERT INTO panel (template_id, company, key, type, title, x, y, w, h, description) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 6, 4, '{}')", (template_id, company, key, panel_type, key, x, y))
    ids = dict(empty_database.execute("SELECT key, id FROM panel").fetchall())

    assert migrate(empty_database) == ["0009_panel_order_and_level.sql", "0010_run_steps.sql",
                                       "0011_thread_message.sql", "0012_panel_tabs.sql",
                                       "0013_projection_reasoning.sql", "0014_drop_ten_assumption_projections.sql",
                                       "0015_year_end_changes.sql"]

    found = empty_database.execute("SELECT key, place, level FROM panel ORDER BY company NULLS FIRST, place").fetchall()
    assert found == [
        ("tile_revenue", 1, "glance"), ("revenue_and_margins", 5, "trend"), ("returns", 8, "trend"),
        ("per_share", 9, "trend"), ("cash_spent", 14, "trend"), ("income_statement", 20, "trend"),
        ("left", 1, "glance"), ("right", 2, "trend"), ("lower", 3, "trend"),
    ]
    assert dict(empty_database.execute("SELECT key, id FROM panel").fetchall()) == ids
    columns = empty_database.execute("SELECT column_name FROM information_schema.columns "
                                     "WHERE table_name IN ('panel', 'panel_override')").fetchall()
    assert {name for (name,) in columns}.isdisjoint({"x", "y", "w", "h"})


@pytest.mark.parametrize("level", ["huge", None])
def test_a_panel_is_stored_only_with_a_known_level(connection, level):
    with pytest.raises(psycopg.errors.IntegrityError):
        connection.execute("INSERT INTO panel (template_id, key, type, title, place, level, tab, description) "
                           "SELECT id, 'sales', 'line', 'Sales', 1, %s, 'peers', '{}' FROM layout_template", (level,))


@pytest.mark.parametrize("tab", ["charts", None])
def test_a_panel_is_stored_only_with_a_known_tab(connection, tab):
    with pytest.raises(psycopg.errors.IntegrityError):
        connection.execute("INSERT INTO panel (template_id, key, type, title, place, level, tab, description) "
                           "SELECT id, 'sales', 'line', 'Sales', 1, 'trend', %s, '{}' FROM layout_template", (tab,))


def test_an_arranged_company_keeps_its_page_and_its_panels_start_on_their_tabs(empty_database):
    apply_those_before(empty_database, "0012_panel_tabs.sql")
    empty_database.execute("INSERT INTO company (ticker, cik, name, fiscal_year_end) VALUES ('NKE', '1', 'Nike', '--05-31')")
    template = empty_database.execute("SELECT id FROM layout_template").fetchone()[0]
    for place, standard in enumerate(reversed(STANDARD_PANELS), 1):
        empty_database.execute(
            "INSERT INTO panel (template_id, key, type, title, place, level, description) "
            "VALUES (%s, %s, 'line', 'Title', %s, 'trend', '{}')", (template, standard["key"], place))
    copied = empty_database.execute("INSERT INTO layout_template (name) VALUES ('Copied') RETURNING id").fetchone()[0]
    empty_database.execute(
        "INSERT INTO panel (template_id, key, type, title, place, level, description) "
        "SELECT %s, key, type, title, place, level, description FROM panel WHERE template_id = %s", (copied, template))
    empty_database.execute("INSERT INTO panel (template_id, key, type, title, place, level, description) "
                           "VALUES (%s, 'added', 'line', 'Added', 50, 'trend', '{}')", (copied,))
    empty_database.execute("INSERT INTO panel (company, key, type, title, place, level, description) "
                           "VALUES ('NKE', 'own', 'line', 'Own', 40, 'glance', '{}')")
    empty_database.execute(
        "INSERT INTO panel_override (company, panel_id, place, level, title, hidden) "
        "SELECT 'NKE', id, 3, 'all_data', 'Payback', true FROM panel WHERE key = 'returns' AND template_id = %s", (template,))
    arranged = empty_database.execute("SELECT * FROM panel_override").fetchall()

    assert migrate(empty_database) == ["0012_panel_tabs.sql", "0013_projection_reasoning.sql",
                                       "0014_drop_ten_assumption_projections.sql",
                                       "0015_year_end_changes.sql"]

    found = empty_database.execute("SELECT key, place, tab FROM panel WHERE template_id = %s ORDER BY place",
                                   (template,)).fetchall()
    assert found == [(each["key"], place, each["tab"]) for place, each in enumerate(STANDARD_PANELS, 1)]
    assert empty_database.execute("SELECT key, place, tab FROM panel WHERE template_id = %s ORDER BY place",
                                  (copied,)).fetchall() == [
        *((each["key"], place, each["tab"]) for place, each in enumerate(reversed(STANDARD_PANELS), 1)),
        ("added", 50, "overview")]
    assert empty_database.execute("SELECT place, level, tab FROM panel WHERE key = 'own'").fetchall() == [
        (40, "glance", "overview")]
    assert empty_database.execute(
        "SELECT company, panel_id, place, level, title, hidden FROM panel_override").fetchall() == [
        (company, panel_id, 3, "all_data", "Payback", True) for company, panel_id, *_ in arranged]
