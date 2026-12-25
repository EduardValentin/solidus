import pytest

from solidus.figures.facade import row_position, row_reading, RowPosition, RowReading

PASSAGE = """Store openings by brand | 2026 | 2025
Stores   opened in 2026 | 41 | (1,204) | -3.5
"""


def test_a_table_row_gives_its_label_and_cell():
    assert row_position(PASSAGE, "41") == RowPosition("Stores opened in 2026", 1)
    assert row_position(PASSAGE, "(1,204)") == RowPosition("Stores opened in 2026", 2)
    assert row_position(PASSAGE, "-3.5") == RowPosition("Stores opened in 2026", 3)


def test_prose_gives_no_row():
    assert row_position("We opened 41 stores in the quarter.", "41") is None
    assert row_position("Stores 41 | 410 | 4.1", "41") is None


def test_a_row_cell_with_another_sign_is_skipped():
    assert row_position("Change | (41) | 41", "41") == RowPosition("Change", 2)
    assert row_position("Change | 41 | $ (41)", "(41)") == RowPosition("Change", 2)


def test_half_of_a_bracketed_negative_is_skipped():
    assert row_position("Change | (41 | ) | 41", "(41)") is None
    assert row_position("Change | (41 | ) | 41", "41") == RowPosition("Change", 3)


RELEASE = """Results
Revenues | $ | 11,023 | $ | 12,427 | -11 | %
Gross margin | 40.3 % | (1,204) | n/a
"""


def test_the_number_in_the_same_cell_of_the_labelled_row_is_read():
    line = "Revenues | $ | 11,023 | $ | 12,427 | -11 | %"
    assert row_reading(RELEASE, "Revenues", 2, "USD") == RowReading("11,023", line)
    assert row_reading(RELEASE, "Revenues", 5, "percent") == RowReading("-11", line)
    assert row_reading(RELEASE, "Gross margin", 1, "percent").number_as_written == "40.3"
    assert row_reading(RELEASE, "Gross margin", 2, "USD").number_as_written == "(1,204)"


def test_a_label_found_twice_is_not_read():
    assert row_reading(RELEASE + "Revenues | 9,000\n", "Revenues", 2, "USD") == (
        'the row "Revenues" appears 2 times in <document>')


def test_a_row_that_also_occurs_inside_a_longer_line_is_not_read():
    assert row_reading("Stores | 41\nOutlet Stores | 41\n", "Stores", 1, "count") == "the row occurs 2 times in <document>"


def test_a_label_not_found_is_not_read():
    assert row_reading(RELEASE, "Operating income", 1, "USD") == 'the row "Operating income" was not found in <document>'


@pytest.mark.parametrize("cell_position", [1, 3, 4, 5, 9])
def test_a_cell_that_is_not_one_number_is_not_read(cell_position):
    text = "Gross margin | $ | 40 | (41 | n/a | 1.2.3\n"
    assert row_reading(text, "Gross margin", cell_position, "USD") == (
        f'the row "Gross margin" has no single number in cell {cell_position}')


def test_a_label_matches_whatever_its_case_and_spacing():
    reading = row_reading("  GROSS   Margin | 40.3 %\n", "gross margin", 1, "percent")

    assert reading == RowReading("40.3", "GROSS   Margin | 40.3 %")


@pytest.mark.parametrize("row", ["Stores | 5 % | 7", "Stores | 5% | 7", "Stores | (5) % | 7", "Stores | 5 | % | 7"])
@pytest.mark.parametrize("unit", ["count", "USD", "USD per share"])
def test_a_percent_is_not_read_for_a_unit_that_is_not_percent(row, unit):
    assert row_reading(row, "Stores", 1, unit) == (
        f'the row "Stores" has a percent in cell 1, and the KPI\'s unit is {unit}')


@pytest.mark.parametrize("row", ["Margin | $5 | 7", "Margin | € (5) | 7", "Margin | $ | 5 | 7", "Margin | US$ | 5 | 7"])
@pytest.mark.parametrize("unit", ["percent", "count"])
def test_a_currency_amount_is_read_only_for_a_money_unit(row, unit):
    position = 2 if "$ |" in row else 1

    assert row_reading(row, "Margin", position, unit) == (
        f'the row "Margin" has a currency amount in cell {position}, and the KPI\'s unit is {unit}')


@pytest.mark.parametrize("unit", ["USD", "USD per share"])
def test_a_currency_amount_is_read_for_a_money_unit(unit):
    assert row_reading("Sales | $ | 5 | 7", "Sales", 2, unit).number_as_written == "5"
    assert row_reading("Sales | $5 | 7", "Sales", 1, unit).number_as_written == "5"


@pytest.mark.parametrize("scale", ["million", "Millions", "(in thousands)", "bn", "M", "billion shares"])
@pytest.mark.parametrize("unit", ["count", "USD", "USD per share", "percent"])
def test_a_number_with_its_scale_in_the_next_cell_is_not_read(scale, unit):
    assert row_reading(f"Members | 5 | {scale}", "Members", 1, unit) == (
        f'the row "Members" has a scale in cell 1, and the KPI\'s unit is {unit}')


@pytest.mark.parametrize("after", ["7", "members", "n/a", "months"])
def test_another_next_cell_is_not_a_scale(after):
    assert row_reading(f"Members | 5 | {after}", "Members", 1, "count").number_as_written == "5"


def test_a_plain_number_is_read_for_a_percent_and_a_count():
    assert row_reading("(in percent)\nMargin | 5 | 7 | %\n", "Margin", 1, "percent").number_as_written == "5"
    assert row_reading("Stores | 5 | 7 | %\n", "Stores", 1, "count").number_as_written == "5"
