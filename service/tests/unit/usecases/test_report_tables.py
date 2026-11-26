from contextlib import closing
from datetime import date
from datetime import UTC, datetime

import pytest

from research_data.reports.tables.catalogue import TABLE_NAMES, UnknownReportTable
from research_data.reports.tables.presented import statement_as_presented
from research_data.domain.records import Breakdown, BreakdownMember, Company, TextFigure
from research_data.usecases.collect_company import collect_company
from research_data.usecases.read import read_data
from research_data.usecases.report_tables import check_report, place_tables, read_table, report_data
from research_data.usecases.derivation import save_breakdown
from research_data.usecases.projections import compute_projections

REVENUE_BY_TABLES = {name for name in TABLE_NAMES if name.startswith("revenue_by_")}


def test_a_table_is_read_as_markdown(collected_mini):
    answer = read_table(collected_mini, subject="MINI", table="income_statement")

    assert answer["table"] == "income_statement"
    lines = answer["markdown"].splitlines()
    assert lines[0].startswith("**Income statement (")
    assert "FY2024" in lines[2] and "FY2025" in lines[2]


def test_a_quarter_table_takes_its_quarter_from_the_spec(sqlite_collected_mini):
    quarters = read_data(sqlite_collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    answer = read_table(sqlite_collected_mini, subject="MINI", table=f"quarter_results FY{year}Q{number}")

    assert answer["markdown"].startswith(f"**FY{year} Q{number} results (")


def _row(markdown: str, label: str) -> list[str]:
    [line] = [line for line in markdown.splitlines() if line.startswith(f"| {label} |")]
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_nike_tables_show_its_real_figures_in_their_units(context_nike):
    collect_company(context_nike, subject="NKE", ticker="NKE")

    income = read_table(context_nike, subject="NKE", table="income_statement")["markdown"]
    cash_flow = read_table(context_nike, subject="NKE", table="cash_flow")["markdown"]

    assert _row(income, "Revenue") == ["Revenue", "46,398"]
    assert _row(income, "Gross profit") == ["Gross profit", "19,911"]
    assert _row(income, "Gross margin (gross profit as a share of revenue)")[1] == "42.9%"
    assert _row(cash_flow, "Stock-based compensation") == ["Stock-based compensation", "715"]
    assert _row(cash_flow, "Stock-based compensation (as a share of revenue)")[1] == "1.5%"


def test_a_table_for_a_ticker_that_was_not_collected_is_refused(context_mini):
    with pytest.raises(ValueError, match="MINI has not been collected"):
        read_table(context_mini, subject="MINI", table="income_statement")


@pytest.fixture
def peer_only_database(collected_mini):
    with closing(collected_mini.store("PEER")) as store:
        store.upsert_company(Company("ZED", "0000000002", "Zed", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))
    collected_mini.files.save(
        "tickers/PEER/financials.md", "# Financials\n\n<!-- table: income_statement -->\n<!-- end table -->\n")
    return collected_mini


def test_a_database_without_its_subject_is_refused_as_not_collected(peer_only_database):
    report = "tickers/PEER/financials.md"
    with pytest.raises(ValueError, match="^PEER has not been collected$"):
        read_table(peer_only_database, subject="PEER", table="income_statement")
    with pytest.raises(ValueError, match="^PEER has not been collected$"):
        place_tables(peer_only_database, subject="PEER", report=report)
    with pytest.raises(ValueError, match="^PEER has not been collected$"):
        check_report(peer_only_database, subject="PEER", report=report)


def test_an_unknown_table_is_refused(collected_mini):
    with pytest.raises(UnknownReportTable):
        read_table(collected_mini, subject="MINI", table="nonsense")


def test_reading_a_table_does_not_change_the_database(sqlite_collected_mini):
    path = sqlite_collected_mini.database_path("MINI")
    before = path.read_bytes()

    read_table(sqlite_collected_mini, subject="MINI", table="balance_sheet")

    assert path.read_bytes() == before


def test_every_table_that_needs_no_breakdown_builds_for_a_collected_company(sqlite_collected_mini):
    quarters = read_data(sqlite_collected_mini, subject="MINI", table="quarters")
    year, number = max((q["fiscal_year"], q["fiscal_quarter"]) for q in quarters if q["period_type"] == "Q")

    for name in TABLE_NAMES:
        if name in REVENUE_BY_TABLES or name.startswith("projection_"):
            continue
        spec = f"{name} FY{year}Q{number}" if name == "quarter_results" else name
        assert read_table(sqlite_collected_mini, subject="MINI", table=spec)["markdown"].startswith("**")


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


def test_placing_fills_a_new_report_and_names_what_changed(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()

    answer = place_tables(sqlite_collected_mini, subject="MINI", report=report)

    assert answer == {"report": report, "placed": ["income_statement", "balance_sheet"],
                      "changed": ["income_statement", "balance_sheet"], "problems": []}
    text = (sqlite_collected_mini.workspace / report).read_text()
    assert "**Income statement (" in text and "**Balance sheet (" in text
    assert text.startswith("# Financials\n") and text.endswith("Closing words.\n")


def test_placing_again_changes_nothing_and_does_not_rewrite_the_file(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()
    place_tables(sqlite_collected_mini, subject="MINI", report=report)
    path = sqlite_collected_mini.workspace / report
    before = path.stat().st_mtime_ns

    answer = place_tables(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["changed"] == [] and answer["placed"] == ["income_statement", "balance_sheet"]
    assert path.stat().st_mtime_ns == before


def test_a_hand_edit_between_the_markers_is_restored(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()
    place_tables(sqlite_collected_mini, subject="MINI", report=report)
    path = sqlite_collected_mini.workspace / report
    placed = path.read_text()
    path.write_text(placed.replace("**Balance sheet (", "**Hand edited ("))

    answer = place_tables(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["changed"] == ["balance_sheet"]
    assert path.read_text() == placed


def test_a_table_that_cannot_be_built_is_named_and_the_others_are_still_placed(sqlite_collected_mini, sqlite_mini_report):
    specs = ("income_statement", "revenue_by_channel", "quarter_results FY1999Q1", "no_such_table")
    report = sqlite_mini_report(specs)

    answer = place_tables(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["placed"] == ["income_statement"]
    assert len(answer["problems"]) == 3
    text = (sqlite_collected_mini.workspace / report).read_text()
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
def test_a_report_outside_the_tickers_folder_is_refused(sqlite_collected_mini, report, message):
    workspace = sqlite_collected_mini.workspace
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
        place_tables(sqlite_collected_mini, subject="MINI", report=report)


def test_an_absolute_report_path_is_refused(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()

    with pytest.raises(ValueError, match="relative"):
        place_tables(sqlite_collected_mini, subject="MINI", report=str(sqlite_collected_mini.workspace / report))


def placed_report(context, mini_report, prose: str, markers=("income_statement", "balance_sheet")) -> str:
    report = mini_report(markers, before=f"# Financials\n\n{prose}\n")
    place_tables(context, subject="MINI", report=report)
    return report


def test_a_report_whose_figures_are_all_in_its_tables_passes(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "In fiscal 2025 gross margin held at 40.0% and net margin at 12%, on 3 segments.")

    assert check_report(sqlite_collected_mini, subject="MINI", report=report) == {
        "report": report, "status": "pass", "findings": []}


def test_a_figure_that_is_in_no_table_is_reported_with_its_line(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Gross margin was 40.0%.\n\nOperating margin was 71.3%.")

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["status"] == "fail"
    assert answer["findings"] == [
        {"line": 5, "text": "71.3%", "problem": "not in a built table and not recorded from text"}]


def test_a_figure_recorded_from_text_supports_a_citation(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Guidance is revenue of $2.5 billion and a 4.5% yield.")
    assert len(check_report(sqlite_collected_mini, subject="MINI", report=report)["findings"]) == 2
    with closing(sqlite_collected_mini.store("MINI")) as store:
        store.add_text_figure("MINI", TextFigure("revenue guidance", "FY2026", 2_500_000_000.0, "USD",
                                                 "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))
        store.add_text_figure("MINI", TextFigure("yield", "FY2026", 4.5, "percent",
                                                 "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))

    assert check_report(sqlite_collected_mini, subject="MINI", report=report)["status"] == "pass"


def test_a_figure_recorded_in_another_unit_does_not_support_a_citation(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "The yield is 4.5%.")
    with closing(sqlite_collected_mini.store("MINI")) as store:
        store.add_text_figure("MINI", TextFigure("yield", "FY2026", 4.5, "USD per share",
                                                 "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))

    assert check_report(sqlite_collected_mini, subject="MINI", report=report)["status"] == "fail"


def test_a_figure_in_another_report_of_the_same_ticker_supports_a_citation(sqlite_collected_mini, sqlite_mini_report):
    thesis = sqlite_mini_report((), name="thesis.md", before="# Thesis\n\nThe tax rate was 25.0%.\n")
    assert check_report(sqlite_collected_mini, subject="MINI", report=thesis)["status"] == "fail"

    placed_report(sqlite_collected_mini, sqlite_mini_report, "", markers=("returns",))

    assert check_report(sqlite_collected_mini, subject="MINI", report=thesis) == {
        "report": thesis, "status": "pass", "findings": []}


@pytest.mark.parametrize("contents", ["", "\n| Hand typed | 25.0% |\n\n"])
def test_an_empty_or_stale_table_in_another_report_supports_nothing_and_is_named(sqlite_collected_mini, sqlite_mini_report,
                                                                                 contents):
    thesis = sqlite_mini_report((), name="thesis.md", before="# Thesis\n\nThe tax rate was 25.0%. Margin was 99.9%.\n")
    other = sqlite_collected_mini.workspace / "tickers" / "MINI" / "analysis" / "returns.md"
    other.parent.mkdir()
    other.write_text(f"# Returns\n<!-- table: returns -->\n{contents}<!-- end table -->\n", encoding="utf-8")

    assert check_report(sqlite_collected_mini, subject="MINI", report=thesis)["findings"] == [
        {"line": 3, "text": "25.0%",
         "problem": "the returns table in tickers/MINI/analysis/returns.md would hold this figure but is out of date; "
                    "run place_tables on that report"},
        {"line": 3, "text": "99.9%", "problem": "not in a built table and not recorded from text"}]


def test_a_stale_table_is_not_named_when_a_current_copy_supports_the_figure(sqlite_collected_mini, sqlite_mini_report):
    thesis = sqlite_mini_report((), name="thesis.md", before="# Thesis\n\nThe tax rate was 25.0%.\n")
    (sqlite_collected_mini.workspace / "tickers" / "MINI" / "old.md").write_text(
        "<!-- table: returns -->\n| Hand typed |\n<!-- end table -->\n", encoding="utf-8")
    placed_report(sqlite_collected_mini, sqlite_mini_report, "", markers=("returns",))

    assert check_report(sqlite_collected_mini, subject="MINI", report=thesis)["status"] == "pass"


def test_a_table_in_a_report_under_raw_does_not_support_a_citation(sqlite_collected_mini, sqlite_mini_report):
    thesis = sqlite_mini_report((), name="thesis.md", before="# Thesis\n\nThe tax rate was 25.0%.\n")
    raw = sqlite_collected_mini.workspace / "tickers" / "MINI" / ".RAW"
    raw.mkdir()
    (raw / "draft.md").write_text("<!-- table: returns -->\n\n<!-- end table -->\n")

    assert check_report(sqlite_collected_mini, subject="MINI", report=thesis)["status"] == "fail"


def test_a_table_edited_by_hand_is_reported_out_of_date_and_not_changed(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Gross margin was 40.0%.")
    path = sqlite_collected_mini.workspace / report
    edited = path.read_text().replace("**Balance sheet (", "**Hand edited (")
    path.write_text(edited)
    marker_line = edited.splitlines().index("<!-- table: balance_sheet -->") + 1

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": marker_line, "text": "balance_sheet", "problem": "the table is out of date"}]
    assert path.read_text() == edited


def test_a_marker_that_was_never_placed_is_reported(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report(("income_statement",))
    path = sqlite_collected_mini.workspace / report
    path.write_text("# Financials\n\n<!-- table: income_statement -->\n\nGross margin was 40.0%.\n")

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 3, "text": "income_statement", "problem": "the table is not placed"},
        {"line": 5, "text": "40.0%", "problem": "not in a built table and not recorded from text"}]


def test_a_marker_whose_table_cannot_be_built_is_reported_with_the_reason(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "", markers=("income_statement", "no_such_table"))

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    [finding] = answer["findings"]
    assert finding["text"] == "no_such_table"
    assert finding["problem"].startswith("no_such_table is not a report table")


def test_a_figure_inside_a_table_the_analyst_wrote_is_checked(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "| Measure | Value |\n| --- | --- |\n| Gross margin | 40.0% |\n| Revenue | $9.9 billion |")

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 6, "text": "$9.9 billion", "problem": "not in a built table and not recorded from text"}]


def test_a_bare_number_in_an_analysts_table_under_a_unit_heading_is_reported(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "| Year | Revenue ($ millions) | Net income |\n| --- | --- | --- |\n"
                           "| FY2025 | 99,999 | 12,345 |\n\nRevenue was 99,999 in millions of dollars.")

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    problem = "write the unit with this figure; a unit in a table heading is not read"
    assert answer["status"] == "fail"
    assert answer["findings"] == [{"line": 5, "text": "99,999", "problem": problem},
                                  {"line": 5, "text": "12,345", "problem": problem}]


def test_a_pasted_copy_of_a_built_table_is_reported(sqlite_collected_mini, sqlite_mini_report):
    pasted = read_table(sqlite_collected_mini, subject="MINI", table="income_statement")["markdown"]
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, f"Revenue is shown below.\n\n{pasted}", markers=())

    lines = (sqlite_collected_mini.workspace / report).read_text().splitlines()
    revenue_line = next(number for number, line in enumerate(lines, start=1) if line.startswith("| Revenue |"))
    revenue_cells = [cell.strip() for cell in lines[revenue_line - 1].strip("|").split("|")][1:]

    findings = check_report(sqlite_collected_mini, subject="MINI", report=report)["findings"]

    problem = "write the unit with this figure; a unit in a table heading is not read"
    assert [(f["text"], f["problem"]) for f in findings if f["line"] == revenue_line] == [
        (cell, problem) for cell in revenue_cells]


def test_checking_changes_neither_the_report_nor_the_database(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Operating margin was 71.3%.")
    path = sqlite_collected_mini.workspace / report
    path.write_text(path.read_text().replace("**Balance sheet (", "**Hand edited ("))
    database = sqlite_collected_mini.database_path("MINI")
    before = (path.read_bytes(), path.stat().st_mtime_ns, database.read_bytes())

    check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert (path.read_bytes(), path.stat().st_mtime_ns, database.read_bytes()) == before


def test_a_report_that_is_not_utf8_is_refused(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()
    (sqlite_collected_mini.workspace / report).write_bytes(b"Margin was 40.0% \xff\n")

    with pytest.raises(ValueError, match="UTF-8"):
        check_report(sqlite_collected_mini, subject="MINI", report=report)


def test_placing_tables_in_a_report_that_is_not_utf8_is_refused_by_name(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()
    (sqlite_collected_mini.workspace / report).write_bytes(b"<!-- table: returns -->\n\xff\n<!-- end table -->\n")

    with pytest.raises(ValueError, match=f"^{report} is not UTF-8 text$"):
        place_tables(sqlite_collected_mini, subject="MINI", report=report)


def test_a_stored_breakdown_that_adds_up_in_no_year_is_refused_with_the_check_to_read(collected_mini):
    with closing(collected_mini.store("MINI")) as store:
        save_breakdown(store, "MINI", Breakdown("segments", "revenue", (BreakdownMember("Widgets", ("mini:Nothing",)),),
                                              None, None))

    with pytest.raises(ValueError, match=(
            "^the segments breakdown is stored but does not add up in any year; read the checks table$")):
        read_table(collected_mini, subject="MINI", table="revenue_by_segment")


def test_a_report_path_outside_the_tickers_folder_is_refused_by_the_check(collected_mini):
    with pytest.raises(ValueError, match=r"\.raw"):
        check_report(collected_mini, subject="MINI", report="tickers/MINI/.raw/x.md")


def test_another_report_that_is_not_utf8_is_refused_by_name(sqlite_collected_mini, sqlite_mini_report):
    report = sqlite_mini_report()
    (sqlite_collected_mini.workspace / "tickers" / "MINI" / "notes").mkdir()
    (sqlite_collected_mini.workspace / "tickers" / "MINI" / "notes" / "old.md").write_bytes(b"\xff\n")

    with pytest.raises(ValueError, match="tickers/MINI/notes/old.md is not UTF-8"):
        check_report(sqlite_collected_mini, subject="MINI", report=report)


def test_a_figure_whose_scale_cannot_be_read_is_reported_whatever_was_recorded(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Revenue reached $46.4 bil.")
    with closing(sqlite_collected_mini.store("MINI")) as store:
        store.add_text_figure("MINI", TextFigure("dividend", "FY2026", 46.4, "USD per share",
                                                 "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 3, "text": "$46.4 bil", "problem": "the figure's scale cannot be read"}]


@pytest.fixture
def unreadable(collected_mini):
    locked: list = []
    yield locked.append
    for path in locked:
        path.chmod(0o644)


def test_a_report_that_cannot_be_opened_is_refused_by_name(sqlite_collected_mini, sqlite_mini_report, unreadable):
    report = sqlite_mini_report()
    path = sqlite_collected_mini.workspace / report
    path.chmod(0)
    unreadable(path)

    with pytest.raises(ValueError, match="tickers/MINI/financials.md cannot be read"):
        check_report(sqlite_collected_mini, subject="MINI", report=report)


def test_another_report_that_cannot_be_opened_is_refused_by_name(sqlite_collected_mini, sqlite_mini_report, unreadable):
    report = sqlite_mini_report()
    other = sqlite_collected_mini.workspace / "tickers" / "MINI" / "thesis.md"
    other.write_text("x\n")
    other.chmod(0)
    unreadable(other)

    with pytest.raises(ValueError, match="tickers/MINI/thesis.md cannot be read"):
        check_report(sqlite_collected_mini, subject="MINI", report=report)


def test_a_built_table_that_reads_as_a_marker_cannot_break_the_check(sqlite_collected_mini, sqlite_mini_report, monkeypatch):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "", markers=("income_statement",))
    monkeypatch.setattr("research_data.usecases.report_tables.render",
                        lambda table: "<!-- table: income_statement -->\n")

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 5, "text": "income_statement", "problem": "the table is out of date"}]


def record_eps(context, value: float) -> None:
    with closing(context.store("MINI")) as store:
        store.add_text_figure("MINI", TextFigure("diluted eps", "FY2025", value, "USD per share",
                                                 "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))


def test_plain_dollars_in_a_sentence_not_about_per_share_amounts_are_not_backed_by_eps(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Revenue was $46.4.")
    record_eps(sqlite_collected_mini, 46.4)

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 3, "text": "$46.4", "problem": "not in a built table and not recorded from text"}]


def test_plain_dollars_in_a_sentence_about_per_share_amounts_are_backed_by_eps(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Diluted EPS was $46.40.")
    record_eps(sqlite_collected_mini, 46.4)

    assert check_report(sqlite_collected_mini, subject="MINI", report=report)["status"] == "pass"


def test_a_row_under_an_earnings_per_share_header_is_backed_by_eps(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "| Year | Earnings per share |\n| --- | --- |\n| FY2025 | $46.40 |")
    record_eps(sqlite_collected_mini, 46.4)

    assert check_report(sqlite_collected_mini, subject="MINI", report=report)["status"] == "pass"


def test_amounts_in_an_analysts_table_scaled_by_its_header_are_never_backed_by_per_share_figures(
        sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "| Year | Revenue ($B) | Net income ($B) | Diluted EPS |\n| --- | --- | --- | --- |\n"
                           "| FY2025 | $46.4 | $8.2 | $2.10 |")
    with closing(sqlite_collected_mini.store("MINI")) as store:
        for name, value in (("eps a", 46.4), ("eps b", 8.2), ("diluted eps", 2.1)):
            store.add_text_figure("MINI", TextFigure(name, "FY2025", value, "USD per share",
                                                     "tickers/MINI/.raw/documents/MINI/release.txt", None, "sha"))

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 5, "text": "$46.4", "problem": "not in a built table and not recorded from text"},
        {"line": 5, "text": "$8.2", "problem": "not in a built table and not recorded from text"}]


def test_an_amount_that_could_be_per_share_or_scaled_is_reported(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "Diluted EPS was $2.10 and $8.2 billion was returned to shareholders.")
    record_eps(sqlite_collected_mini, 2.1)

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 3, "text": "$2.10", "problem": 'write the scale or "per share" with this figure'},
        {"line": 3, "text": "$8.2 billion", "problem": "not in a built table and not recorded from text"}]


def test_an_amount_joined_to_a_scaled_amount_on_a_wrapped_line_is_reported(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report,
                           "For FY2025, diluted EPS and free cash flow were\n"
                           "$2.10 and $8.2B, respectively, both records.")
    record_eps(sqlite_collected_mini, 2.1)

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 4, "text": "$2.10", "problem": 'write the scale or "per share" with this figure'},
        {"line": 4, "text": "$8.2B", "problem": "not in a built table and not recorded from text"}]


def test_per_share_wording_on_the_line_before_a_wrapped_amount_lets_eps_back_it(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Diluted EPS for the year was\n$2.10.")
    record_eps(sqlite_collected_mini, 2.1)

    assert check_report(sqlite_collected_mini, subject="MINI", report=report)["status"] == "pass"


def test_a_currency_amount_with_a_scale_is_not_backed_by_a_per_share_figure(sqlite_collected_mini, sqlite_mini_report):
    report = placed_report(sqlite_collected_mini, sqlite_mini_report, "Dividends were $2.5 billion.")
    record_eps(sqlite_collected_mini, 2_500_000_000.0)

    answer = check_report(sqlite_collected_mini, subject="MINI", report=report)

    assert answer["findings"] == [
        {"line": 3, "text": "$2.5 billion", "problem": "not in a built table and not recorded from text"}]


ASSUMPTIONS = {
    "revenue_growth_pct_year1": 10.0, "revenue_growth_pct_year5": 6.0, "net_margin_pct_year1": 12.0,
    "net_margin_pct_year5": 14.0, "fcf_margin_pct_year1": 10.0, "fcf_margin_pct_year5": 12.0,
    "share_count_change_pct": -1.0, "dividend_per_share_year1": 0.5, "dividend_growth_pct": 5.0, "pe_year5": 20.0,
}
PROJECTION_MARKERS = ("projection_assumptions", "projection_case base", "projection_summary")


def _compute_three(context):
    for case, margin in (("bull", 16.0), ("base", 14.0), ("bear", 10.0)):
        answer = compute_projections(context, subject="MINI", case=case, stage="proposed",
                                     assumptions={**ASSUMPTIONS, "net_margin_pct_year5": margin})
        assert answer.accepted, answer.reasons


def _base_yearly_return(context) -> str:
    with closing(context.read_store("MINI")) as store:
        [base] = [stored for stored in store.projection_cases("MINI") if stored.case == "base"]
    return f"{base.yearly_return_pct:.1f}%"


def test_placing_and_checking_a_report_with_projection_tables(projectable_mini, mini_report):
    _compute_three(projectable_mini)
    prose = f"The base case returns {_base_yearly_return(projectable_mini)} a year."
    report = mini_report(PROJECTION_MARKERS, before=f"# Projections\n\n{prose}\n")

    placed = place_tables(projectable_mini, subject="MINI", report=report)

    assert placed["placed"] == list(PROJECTION_MARKERS) and placed["problems"] == []
    text = projectable_mini.files.read(report).decode()
    assert "**What each case returns" in text and "**Base case, five years from FY" in text
    assert check_report(projectable_mini, subject="MINI", report=report) == {
        "report": report, "status": "pass", "findings": []}


def test_a_figure_of_an_unstored_case_fails_the_check(projectable_mini, mini_report):
    compute_projections(projectable_mini, subject="MINI", case="base", stage="proposed", assumptions=ASSUMPTIONS)
    report = mini_report(("projection_case base",), before="# Projections\n\nThe bull case returns 99.9% a year.\n")
    place_tables(projectable_mini, subject="MINI", report=report)

    findings = check_report(projectable_mini, subject="MINI", report=report)["findings"]

    assert [(finding["text"], finding["problem"]) for finding in findings] == [
        ("99.9%", "not in a built table and not recorded from text")]


def test_a_marker_for_projections_that_are_not_stored_is_left_as_it_was(projectable_mini, mini_report):
    report = mini_report(("projection_summary",))
    before = projectable_mini.files.read(report)

    placed = place_tables(projectable_mini, subject="MINI", report=report)

    assert projectable_mini.files.read(report) == before
    assert placed["problems"] == ["no projections are stored for MINI; compute them with compute_projections"]


def test_a_collection_after_the_projections_leaves_the_placed_tables_current(projectable_mini, mini_report):
    _compute_three(projectable_mini)
    prose = f"The base case returns {_base_yearly_return(projectable_mini)} a year."
    report = mini_report(PROJECTION_MARKERS, before=f"# Projections\n\n{prose}\n")
    place_tables(projectable_mini, subject="MINI", report=report)
    with closing(projectable_mini.store("MINI")) as store:
        store.set_price("MINI", date(2026, 11, 19), 250.0, "fake")

    collect_company(projectable_mini, subject="MINI", ticker="MINI")

    assert check_report(projectable_mini, subject="MINI", report=report)["status"] == "pass"
