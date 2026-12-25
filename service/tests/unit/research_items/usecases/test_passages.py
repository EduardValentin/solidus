from solidus.research_items.usecases.facade import bounded, Excerpt, Line, matching, Passage


def test_a_phrase_is_found_whatever_its_case_and_spacing():
    lines = ["Gross  Margin\tfell", "gross", "margin", "Gross margins (a.b) rose", "Grossmargin"]
    assert [passage.line for passage in matching(lines, "  gross   MARGIN ")] == [1, 4]
    assert [passage.line for passage in matching(lines, "(a.b)")] == [4]
    assert [passage.line for passage in matching(lines, "a.r")] == []


def test_a_passage_has_the_line_before_and_after():
    lines = ["competition first", "quiet", "competition last"]
    assert list(matching(lines, "competition")) == [
        Passage(1, "competition first", "", "quiet"),
        Passage(3, "competition last", "quiet", ""),
    ]


def test_a_match_deep_in_a_long_line_is_inside_the_cut_line():
    long = "a" * 5_000 + " competition " + "b" * 5_000
    [passage] = matching([long, "c" * 700], "competition")
    assert len(passage.text) == 600
    assert "competition" in passage.text
    assert passage.after == "c" * 600


def test_a_match_near_the_start_or_end_of_a_long_line_keeps_600_characters():
    [early] = matching(["x" * 100 + "competition" + "y" * 900], "competition")
    assert early.text == ("x" * 100 + "competition" + "y" * 900)[:600]
    [late] = matching(["x" * 900 + "competition"], "competition")
    assert late.text == ("x" * 900 + "competition")[-600:]


def test_an_empty_file_has_no_passages_and_no_lines():
    assert list(matching([], "competition")) == []
    assert bounded([], 1, None) == Excerpt(1, 0, (), 0)


def test_a_range_of_lines_is_numbered_from_the_first_asked():
    lines = ["one", "two", "three", "four"]
    assert bounded(lines, 2, 3) == Excerpt(2, 3, (Line(2, "two", False), Line(3, "three", False)), 0)
    assert bounded(lines, 4, 9) == Excerpt(4, 4, (Line(4, "four", False),), 0)


def test_a_range_stops_at_200_lines():
    lines = ["line"] * 500
    excerpt = bounded(lines, 1, 5_000)
    assert (excerpt.from_line, excerpt.to_line, len(excerpt.lines), excerpt.left_out) == (1, 200, 200, 300)
    assert (bounded(lines, 201, None).to_line, bounded(lines, 201, None).left_out) == (400, 0)


def test_a_range_stops_at_30000_characters_and_counts_what_it_left_out():
    lines = ["x" * 3_000] * 12
    excerpt = bounded(lines, 1, None)
    assert (excerpt.to_line, len(excerpt.lines), excerpt.left_out) == (10, 10, 2)


def test_a_long_line_is_cut_and_marked():
    excerpt = bounded(["y" * 4_001, "y" * 4_000], 1, None)
    assert excerpt.lines == (Line(1, "y" * 4_000, True), Line(2, "y" * 4_000, False))
