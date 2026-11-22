from research_data.aggregate.tables.placement import Marker, markers, outside_tables, with_tables

TABLE = "| a | b |\n| - | - |\n| 1 | 2 |"


def test_a_table_is_written_between_its_markers():
    text = "intro\n<!-- table: income_statement -->\nold\n<!-- end table -->\noutro\n"

    placed = with_tables(text, {"income_statement": TABLE})

    assert placed == (
        "intro\n<!-- table: income_statement -->\n\n" + TABLE + "\n\n<!-- end table -->\noutro\n")
    assert markers(placed) == [Marker("income_statement", 2, "\n" + TABLE + "\n\n")]


def test_a_start_marker_alone_gets_its_table_and_an_end_marker():
    text = "intro\n<!-- table: income_statement -->\nnext paragraph\n"

    placed = with_tables(text, {"income_statement": TABLE})

    assert placed == (
        "intro\n<!-- table: income_statement -->\n\n" + TABLE + "\n\n<!-- end table -->\nnext paragraph\n")
    assert markers(text) == [Marker("income_statement", 2, None)]


def test_a_start_marker_at_the_end_of_a_file_without_a_final_newline_gets_its_table():
    placed = with_tables("<!-- table: x -->", {"x": "T"})

    assert placed == "<!-- table: x -->\n\nT\n\n<!-- end table -->"


def test_a_start_marker_on_the_last_line_keeps_the_final_newline():
    assert with_tables("intro\n<!-- table: x -->\n", {"x": "T"}) == (
        "intro\n<!-- table: x -->\n\nT\n\n<!-- end table -->\n")
    assert with_tables("intro\r\n<!-- table: x -->\r\n", {"x": "T"}) == (
        "intro\r\n<!-- table: x -->\r\n\r\nT\r\n\r\n<!-- end table -->\r\n")


def test_a_marker_without_a_table_is_left_as_it_is():
    text = "<!-- table: a -->\nkept\n<!-- end table -->\n<!-- table: b -->\nold\n<!-- end table -->\n"

    placed = with_tables(text, {"b": "T"})

    assert placed.startswith("<!-- table: a -->\nkept\n<!-- end table -->\n")
    assert "kept" in placed and "old" not in placed


def test_text_outside_the_markers_is_unchanged_byte_for_byte():
    text = "intro  \r\n<!-- table: a -->\r\nold\r\n<!-- end table -->\r\n\r\ntail  "

    placed = with_tables(text, {"a": TABLE})

    assert placed == ("intro  \r\n<!-- table: a -->\r\n\r\n" + TABLE.replace("\n", "\r\n")
                      + "\r\n\r\n<!-- end table -->\r\n\r\ntail  ")


def test_the_same_table_can_be_placed_twice_in_one_report():
    text = "<!-- table: a -->\n<!-- end table -->\nmid\n<!-- table: a -->\nstale\n<!-- end table -->\n"

    placed = with_tables(text, {"a": "T"})

    assert placed.count("\nT\n") == 2
    assert [marker.content for marker in markers(placed)] == ["\nT\n\n", "\nT\n\n"]


def test_a_marker_must_be_a_whole_line():
    text = "see <!-- table: a --> here\n  <!-- table: a -->\n"

    assert markers(text) == []


def test_outside_tables_skips_markers_and_their_content_and_keeps_line_numbers():
    text = "one\n<!-- table: a -->\ninside\n<!-- end table -->\nfive\n<!-- table: b -->\nseven\n"

    assert outside_tables(text) == [(1, "one"), (5, "five"), (7, "seven")]


def test_a_rendered_table_has_exactly_one_blank_line_before_the_end_marker():
    text = "<!-- table: a -->\n<!-- end table -->\n"

    placed = with_tables(text, {"a": TABLE + "\n"})

    assert placed == "<!-- table: a -->\n\n" + TABLE + "\n\n<!-- end table -->\n"
    assert with_tables(placed, {"a": TABLE + "\n"}) == placed
