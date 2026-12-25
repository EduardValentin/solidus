import pytest

from solidus.reports.tables.model import (
    BuiltTable,
    Cell,
    Figure,
    figure_cell,
    figure_text,
    render,
    RowFigure,
    table_data,
    UNITS,
)


def test_amounts_are_shown_in_millions_and_keep_their_exact_value():
    cell = figure_cell(46_398_400_000.0, "USD")

    assert cell.text == "46,398"
    assert cell.figure == Figure(46_398_400_000.0, "USD")


@pytest.mark.parametrize("value, unit, text", [
    (1_481_000_000, "shares", "1,481.0"),
    (2.0986, "USD per share", "2.10"),
    (42.913, "percent", "42.9%"),
    (0.9228, "ratio", "0.92"),
    (46.66, "days", "47"),
    (31_216, "count", "31,216"),
])
def test_each_unit_has_its_own_format(value, unit, text):
    assert figure_cell(value, unit).text == text


def test_every_unit_has_a_format():
    assert all(figure_cell(1.0, unit).figure for unit in UNITS)


def test_a_negative_amount_carries_a_minus_sign():
    assert figure_cell(-1_085_000_000.0, "USD").text == "-1,085"


def test_a_value_that_rounds_to_zero_carries_no_minus_sign():
    assert figure_cell(-0.04, "percent").text == "0.0%"


@pytest.mark.parametrize("status, text", [
    ("not_reported", "not reported"),
    ("unmapped", "—"),
    ("mismatch", "—"),
    ("resolved", "—"),
])
def test_a_missing_figure_reads_as_a_dash_or_as_not_reported(status, text):
    cell = figure_cell(None, "USD", status)

    assert cell == Cell(text)


def test_a_table_renders_as_markdown_with_its_title_and_notes():
    table = BuiltTable(
        name="demo",
        title="Demo (millions of US dollars)",
        columns=("Line", "FY2025", "FY2026"),
        rows=(
            (Cell("Revenue"), figure_cell(1_000_000.0, "USD"), figure_cell(3_000_000.0, "USD")),
            (Cell("Margin"), figure_cell(1.5, "percent"), figure_cell(None, "percent", "not_reported")),
        ),
        notes=("First note.", "Second note."),
    )

    assert render(table) == (
        "**Demo (millions of US dollars)**\n"
        "\n"
        "| Line | FY2025 | FY2026 |\n"
        "| :--- | ---: | ---: |\n"
        "| Revenue | 1 | 3 |\n"
        "| Margin | 1.5% | not reported |\n"
        "\n"
        "First note.\n"
        "\n"
        "Second note.\n"
    )
    assert len(table.figures) == 3


@pytest.mark.parametrize("value, unit, text", [
    (46_398_500_000.0, "USD", "46,399"),
    (-46_398_500_000.0, "USD", "-46,399"),
    (0.125, "USD per share", "0.13"),
    (2.5, "days", "3"),
    (0.25, "percent", "0.3%"),
    (1_481_050_000.0, "shares", "1,481.1"),
])
def test_figures_round_half_up_away_from_zero(value, unit, text):
    assert figure_cell(value, unit).text == text


def test_a_table_as_data_keeps_every_cell_and_note():
    table = BuiltTable(
        "demo", "Demo", ("", "FY2026"),
        ((Cell("Revenue"), figure_cell(3_000_000.0, "USD")),
         (Cell("Margin"), figure_cell(None, "percent", "not_reported"))),
        ("A note.",), (RowFigure("line_item", "revenue"), None),
    )

    assert table_data(table) == {
        "name": "demo",
        "title": "Demo",
        "columns": ["", "FY2026"],
        "rows": [
            {"figure": {"source": "line_item", "name": "revenue"}, "cells": [
                {"text": "Revenue", "value": None, "unit": None},
                {"text": "3", "value": 3_000_000.0, "unit": "USD"}]},
            {"figure": None, "cells": [
                {"text": "Margin", "value": None, "unit": None},
                {"text": "not reported", "value": None, "unit": None}]},
        ],
        "preview_rows": [0, 1],
        "notes": ["A note."],
    }


def test_a_table_with_no_row_figures_says_so_on_every_row():
    table = BuiltTable("demo", "Demo", ("Name",), ((Cell("a"),), (Cell("b"),)))

    assert [row["figure"] for row in table_data(table)["rows"]] == [None, None]


@pytest.mark.parametrize("value, unit, status, text", [
    (46_398_400_000.0, "USD", "resolved", "46,398"),
    (-0.04, "percent", "computed", "0.0%"),
    (None, "USD", "not_reported", "not reported"),
    (None, "USD", "unmapped", "—"),
    (104.25, "index", "computed", "104.3"),
    (1_234_567.0, "stores", "resolved", "1,234,567"),
    (12.5, "stores", "resolved", "12.5"),
])
def test_a_figure_is_written_with_the_format_of_its_unit(value, unit, status, text):
    assert figure_text(value, unit, status) == text
