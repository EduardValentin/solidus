import pytest

from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.facade import EXCLUDED_PHRASES, prose_findings

NO_TABLE = "a section holds no table; a table is shown by a panel"
NO_HEADING = "a section holds no heading"


def test_plain_prose_has_no_finding():
    body = "Nike sells shoes.\n\nIt also sells clothing - and equipment.\n\n---\n\n#1 in running."
    assert prose_findings(body, 300) == ()


@pytest.mark.parametrize("table", [
    "| Year | Revenue |\n|---|---|\n| 2025 | 1 |",
    "  | Year |  ",
    "Year | Revenue\n:--- | ---:",
    "--|--",
])
def test_a_table_is_a_finding_on_its_first_table_line(table):
    first = 4 if table.startswith("Year") else 3
    assert prose_findings(f"Intro.\n\n{table}", 300) == (Finding("table", first, NO_TABLE),)


def test_two_tables_apart_are_two_findings():
    assert [f.line for f in prose_findings("| a |\n| b |\n\ntext\n| c |", 300)] == [1, 5]


@pytest.mark.parametrize("heading, line", [
    ("# Title", 3),
    ("###### Small", 3),
    ("Title\n=====", 4),
    ("Title\n-", 4),
])
def test_a_heading_is_a_finding_on_its_marker_line(heading, line):
    assert prose_findings(f"Intro.\n\n{heading}", 300) == (Finding("heading", line, NO_HEADING),)


@pytest.mark.parametrize("body", ["####### seven", "#hashtag", "text\n\n---", "# A\n---"])
def test_only_a_line_of_text_is_underlined_into_a_heading(body):
    assert [f.line for f in prose_findings(body, 300)] == ([1] if body == "# A\n---" else [])


def test_an_underline_below_a_table_line_is_no_heading():
    assert [f.rule for f in prose_findings("| a |\n---", 300)] == ["table"]


def test_a_text_past_its_limit_names_the_line_where_the_limit_is_passed():
    body = "one two three\nfour five\nsix seven"
    assert prose_findings(body, 4) == (Finding("too_long", 2, "7 words; the limit is 4"),)
    assert prose_findings(body, 5) == (Finding("too_long", 3, "7 words; the limit is 5"),)
    assert prose_findings(body, 7) == ()


def test_each_occurrence_of_an_excluded_phrase_is_a_finding_with_its_line():
    body = "The consensus is high.\nNo price\ntarget, and no consensus."
    assert prose_findings(body, 300) == (
        Finding("excluded_phrase", 1, '"consensus" is excluded; say it without that term'),
        Finding("excluded_phrase", 2, '"price target" is excluded; say it without that term'),
        Finding("excluded_phrase", 3, '"consensus" is excluded; say it without that term'),
    )


def test_an_excluded_phrase_is_found_whatever_its_case():
    assert [f.text.split('"')[1] for f in prose_findings("A REVERSE dcf.\nA Watch  List.", 300)] == [
        "reverse DCF", "watch list"]


def test_an_excluded_phrase_is_matched_only_as_whole_words():
    assert prose_findings("Probabilityx, convictions and a preconsensus view.", 300) == ()


def test_findings_are_ordered_by_line():
    body = "conviction\n# Title\n| a |"
    assert [(f.rule, f.line) for f in prose_findings(body, 300)] == [
        ("excluded_phrase", 1), ("heading", 2), ("table", 3)]


def test_the_excluded_phrases_are_the_eleven_of_the_anti_goals():
    assert EXCLUDED_PHRASES == (
        "position size", "sell trigger", "watch list", "buy zone", "margin of safety", "conviction", "consensus",
        "reverse DCF", "probability", "price target", "analyst estimate")
