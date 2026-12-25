from solidus.figures.facade import row_position, RowPosition

PASSAGE = """Store openings by brand | 2026 | 2025
Stores   opened in 2026 | 41 | (1,204) | 3.5
"""


def test_a_table_row_gives_its_label_and_cell():
    assert row_position(PASSAGE, "41") == RowPosition("Stores opened in 2026", 1)
    assert row_position(PASSAGE, "(1,204)") == RowPosition("Stores opened in 2026", 2)
    assert row_position(PASSAGE, "-3.5") == RowPosition("Stores opened in 2026", 3)


def test_prose_gives_no_row():
    assert row_position("We opened 41 stores in the quarter.", "41") is None
    assert row_position("Stores 41 | 410 | 4.1", "41") is None
