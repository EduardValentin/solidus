from contextlib import closing

import pytest

from research_data.aggregate.tables.catalogue import TABLE_NAMES, UnknownReportTable
from research_data.aggregate.tables.presented import statement_as_presented
from research_data.usecases.read import read_data
from research_data.usecases.report_tables import place_tables, read_table, report_data

REVENUE_BY_TABLES = {name for name in TABLE_NAMES if name.startswith("revenue_by_")}


def test_a_table_is_read_as_markdown(collected_mini):
    answer = read_table(collected_mini, subject="MINI", table="income_statement")

    assert answer["table"] == "income_statement"
    lines = answer["markdown"].splitlines()
    assert lines[0].startswith("**Income statement (")
    assert "FY2024" in lines[2] and "FY2025" in lines[2]


def test_a_quarter_table_takes_its_quarter_from_the_spec(collected_mini):
    quarters = read_data(collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    answer = read_table(collected_mini, subject="MINI", table=f"quarter_results FY{year}Q{number}")

    assert answer["markdown"].startswith(f"**FY{year} Q{number} results (")


def test_a_table_for_a_ticker_that_was_not_collected_is_refused(context_mini):
    with pytest.raises(ValueError, match="MINI has not been collected"):
        read_table(context_mini, subject="MINI", table="income_statement")


def test_an_unknown_table_is_refused(collected_mini):
    with pytest.raises(UnknownReportTable):
        read_table(collected_mini, subject="MINI", table="nonsense")


def test_reading_a_table_does_not_change_the_database(collected_mini):
    path = collected_mini.database_path("MINI")
    before = path.read_bytes()

    read_table(collected_mini, subject="MINI", table="balance_sheet")

    assert path.read_bytes() == before


def test_every_table_that_needs_no_breakdown_builds_for_a_collected_company(collected_mini):
    quarters = read_data(collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    for name in TABLE_NAMES:
        if name in REVENUE_BY_TABLES:
            continue
        spec = f"{name} FY{year}Q{number}" if name == "quarter_results" else name
        assert read_table(collected_mini, subject="MINI", table=spec)["markdown"].startswith("**")


@pytest.mark.parametrize("statement", ["income", "balance"])
def test_a_statement_as_presented_has_rows_and_two_columns_of_figures(collected_mini, statement):
    with closing(collected_mini.read_store("MINI")) as store:
        data = report_data(store, "MINI")

    table = statement_as_presented(statement, data.presented[statement], data.subject.name)

    assert len(table.columns) == 3
    assert table.rows and all(len(row) == 3 for row in table.rows)
    assert all(cell.figure is not None for row in table.rows for cell in row[1:])
    assert all(row.unit for row in data.presented[statement])


def test_the_report_data_labels_each_concept_and_lists_the_subject_apart_from_its_peers(collected_mini):
    with closing(collected_mini.read_store("MINI")) as store:
        data = report_data(store, "MINI")

    assert data.subject.ticker == "MINI"
    assert data.subject.labels["mini:TreasuryBillsCurrent"] == "Treasury bills"
    assert set(data.presented) == {"income", "balance"}
    assert list(data.peers) == []


def test_placing_fills_a_new_report_and_names_what_changed(collected_mini, mini_report):
    report = mini_report()

    answer = place_tables(collected_mini, subject="MINI", report=report)

    assert answer == {"report": report, "placed": ["income_statement", "balance_sheet"],
                      "changed": ["income_statement", "balance_sheet"], "problems": []}
    text = (collected_mini.workspace / report).read_text()
    assert "**Income statement (" in text and "**Balance sheet (" in text
    assert text.startswith("# Financials\n") and text.endswith("Closing words.\n")


def test_placing_again_changes_nothing_and_does_not_rewrite_the_file(collected_mini, mini_report):
    report = mini_report()
    place_tables(collected_mini, subject="MINI", report=report)
    path = collected_mini.workspace / report
    before = path.stat().st_mtime_ns

    answer = place_tables(collected_mini, subject="MINI", report=report)

    assert answer["changed"] == [] and answer["placed"] == ["income_statement", "balance_sheet"]
    assert path.stat().st_mtime_ns == before


def test_a_hand_edit_between_the_markers_is_restored(collected_mini, mini_report):
    report = mini_report()
    place_tables(collected_mini, subject="MINI", report=report)
    path = collected_mini.workspace / report
    placed = path.read_text()
    path.write_text(placed.replace("**Balance sheet (", "**Hand edited ("))

    answer = place_tables(collected_mini, subject="MINI", report=report)

    assert answer["changed"] == ["balance_sheet"]
    assert path.read_text() == placed


def test_a_table_that_cannot_be_built_is_named_and_the_others_are_still_placed(collected_mini, mini_report):
    specs = ("income_statement", "revenue_by_channel", "quarter_results FY1999Q1", "no_such_table")
    report = mini_report(specs)

    answer = place_tables(collected_mini, subject="MINI", report=report)

    assert answer["placed"] == ["income_statement"]
    assert len(answer["problems"]) == 3
    text = (collected_mini.workspace / report).read_text()
    for spec in specs[1:]:
        assert f"<!-- table: {spec} -->\n\n<!-- end table -->\n" in text


@pytest.mark.parametrize("report, message", [
    ("../README.md", "must lie under tickers/MINI/"),
    ("tickers/OTHER/x.md", "must lie under tickers/MINI/"),
    ("tickers/MINI/link/x.md", "must lie under tickers/MINI/"),
    ("tickers/MINI/.raw/x.md", r"\.raw"),
    ("tickers/MINI/.RAW/x.md", r"\.raw"),
    ("tickers/MINI/notes.txt", r"ending in \.md"),
    ("tickers/MINI/missing.md", "does not exist"),
])
def test_a_report_outside_the_tickers_folder_is_refused(collected_mini, report, message):
    workspace = collected_mini.workspace
    (workspace / "tickers" / "OTHER").mkdir()
    (workspace / "tickers" / "MINI" / ".raw").mkdir(exist_ok=True)
    outside = workspace.parent / "outside"
    outside.mkdir(exist_ok=True)
    (workspace / "tickers" / "MINI" / "link").symlink_to(outside)
    for target in (workspace / "README.md", workspace / "tickers" / "OTHER" / "x.md",
                   workspace / "tickers" / "MINI" / ".raw" / "x.md", workspace / "tickers" / "MINI" / "notes.txt",
                   outside / "x.md"):
        target.write_text("x")

    with pytest.raises(ValueError, match=message):
        place_tables(collected_mini, subject="MINI", report=report)


def test_an_absolute_report_path_is_refused(collected_mini, mini_report):
    report = mini_report()

    with pytest.raises(ValueError, match="relative"):
        place_tables(collected_mini, subject="MINI", report=str(collected_mini.workspace / report))
