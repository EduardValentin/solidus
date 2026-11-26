import pytest

from research_data.domain.numbers import SCALES
from research_data.usecases.quoted_figures import QuotedFigure, figure_value, quote_refusal

GUIDANCE = "We expect full-year revenue of approximately $12.5 billion."
TEXT = f"""NIKE, Inc. Reports Fiscal 2026 Fourth Quarter Results

Revenues rose 3 percent to $11,697 million. Diluted loss per share was (0.14) dollars.
{GUIDANCE} Gross margin is expected to reach 42.5 percent.
Other revenue was $112.5 million and royalties $12.55 million.
Licensing revenue was $12.5 million in the quarter.
(Dollars in millions, except per share data)
Revenues | 11,697 | 12,500
Operating margin fell -3.2 percent while guidance ranges 10-12 percent.
Cash reached $11.2B at year end.
Diluted earnings per share | 3.95 | 4.10
The board declared a quarterly dividend of $.25 per share.
Net loss per share was ($0.14) and adjusted loss $(0.14) versus ( 0.14 ) a year ago.
Margin moved –3.2 percent and then - 3.2 points.
Supply recovered after COVID-19 disruptions.
Basic earnings were 0.14 per share last year.
Other expense was (
0.27) per share in the year.
Segment revenue was $12.5 million, a billion-dollar goal.
Backlog reached $12.5-billion in total. Debt fell to $12.5 mn this quarter. Cash rose to $12.5 bln this quarter.
Download speed of 12 Mbps on average.
We expect revenue of $12.5 to $13.0 billion next year.
Range A was $12.5-$13.0 billion and range B was $12.5–13.0 billion in total.
The net loss was (12.5) million for the period. The net loss was ($12.5 million) in the year.
Loss per share was (US$0.14) and (¥0.14) and -US$0.14 overall.
Weighted average diluted shares | 1,480.2 | 1,500.1
Gross margin | 44.7% | 43.5%
Its share of revenue was 12.5 percent of the $11 million total.
Employees numbered 83,700 at the end of the year.
Costs were 12.5 thouſand and then 12.5 mİllion overall.
We repurchased 10.2 million shares ($1.1 billion) during the quarter.
The remaining amount ($12.5 million) will be paid next year.
Interest expense was (14) for the year.
NIKE Direct store count by region
NIKE Direct stores | 1,018 | 1,034
Summary Compensation Table
Elliott Hill | 2026 | 1,500,000 | 25,000,000
Loss per share was (US $0.14) in total. Adjusted earnings per share was $0.14 this year.
Highlights – EPS $0.14 for the quarter. Earnings per share (EPS $0.14) rose. Loss was (CAD $0.14) overall.
Fees – A $5 fee applies to each order.
"""
NBSP_TEXT = "Outlook: We expect full-year\nrevenue of approximately  $12.5\r\n billion. More text follows.\n"
LICENSING = "Licensing revenue was $12.5 million in the quarter."
TABLE_ROW = "Revenues | 11,697 | 12,500"
HEADING = "(Dollars in millions, except per share data)"
SHARES_ROW = "Weighted average diluted shares | 1,480.2 | 1,500.1"
STORES_ROW = "NIKE Direct stores | 1,018 | 1,034"
TABLE_REASON = (
    "this document states table amounts in millions; record the row with that scale and quote the heading in "
    "scale_passage, or, if this row's table is not in that scale, quote that table's own heading in scale_passage")
MENTIONS = "the passage mentions {}; record the figure with that scale, or quote a passage that does not mention one"


def quote(**overrides):
    arguments = {"number_as_written": "12.5", "scale": "billions", "unit": "USD", "passage": GUIDANCE} | overrides
    return QuotedFigure(**arguments)


def refusal(text=TEXT, **overrides):
    return quote_refusal(quote(**overrides), text)


def accepted_value(text=TEXT, **overrides):
    assert refusal(text, **overrides) is None
    return figure_value(quote(**overrides))


def per_share(number, passage):
    return refusal(number_as_written=number, scale="units", unit="USD per share", passage=passage)


def per_share_value(number, passage):
    return accepted_value(number_as_written=number, scale="units", unit="USD per share", passage=passage)


def test_a_quote_that_the_text_supports_has_no_refusal_and_a_value_in_whole_units():
    assert refusal() is None
    assert figure_value(quote()) == 12_500_000_000.0


@pytest.mark.parametrize("overrides, reason", [
    ({"number_as_written": "12.5bn"}, "12.5bn is not a number"),
    ({"number_as_written": "1,23"}, "1,23 is not a number"),
    ({"number_as_written": "(12.5"}, "(12.5 is not a number"),
    ({"number_as_written": ""}, " is not a number"),
    ({"number_as_written": "3", "passage": "rose 3 percent"}, "the passage is too short to verify"),
    ({"passage": "we expect full-year revenue of approximately $12.5 billion."}, "the passage is not in the document"),
    ({"number_as_written": "12"}, "12 does not appear in the passage"),
])
def test_each_refusal_gives_its_reason(overrides, reason):
    assert refusal(**overrides) == reason


def test_a_passage_that_is_not_in_the_text_is_refused():
    assert refusal(passage="We expect full-year revenue of approximately $12.5 billion next year.") == (
        "the passage is not in the document")


def test_a_number_that_is_not_in_the_passage_is_refused():
    assert refusal(number_as_written="13.5") == "13.5 does not appear in the passage"


def test_whitespace_differences_do_not_block_a_match():
    assert refusal(NBSP_TEXT, passage="revenue of approximately $12.5 billion") is None


@pytest.mark.parametrize("passage", [
    "We expect full-year revenue of approximately $12.5 billion.",
    "We expect full-year\nrevenue of approximately\n$12.5 billion."])
def test_a_passage_is_found_in_a_paragraph_saved_on_one_line(passage):
    text = "Outlook: We expect full-year revenue of approximately $12.5 billion. More follows."
    assert refusal(text, passage=passage) is None


@pytest.mark.parametrize("passage", [
    "Other revenue was $112.5 million and royalties",
    "and royalties $12.55 million.",
])
def test_a_number_inside_a_longer_number_does_not_match(passage):
    assert refusal(scale="millions", passage=passage) == "12.5 does not appear in the passage"


def test_a_parenthesised_negative_is_negative():
    assert per_share_value("(0.14)", "Diluted loss per share was (0.14) dollars.") == -0.14


def test_a_number_with_thousands_commas_is_parsed():
    assert accepted_value(number_as_written="11,697", scale="millions",
                          passage="Revenues rose 3 percent to $11,697 million.") == 11_697_000_000.0


@pytest.mark.parametrize("number, passage", [
    ("12.5", "12.5 million and royalties"),
    ("12.5", "million and royalties $12.5"),
    ("112", "Other revenue was $112"),
    ("12", "Revenues | 11,697 | 12,500"),
])
def test_a_passage_edge_cannot_hide_part_of_a_longer_number(number, passage):
    assert refusal(number_as_written=number, scale="millions", passage=passage) == (
        f"{number} does not appear in the passage")


def test_a_positive_number_does_not_match_a_bracketed_negative():
    assert per_share("0.14", "Diluted loss per share was (0.14) dollars.") == (
        "0.14 is written as a negative in the passage")


def test_a_positive_number_does_not_match_a_minus_sign():
    assert refusal(number_as_written="3.2", scale="units", unit="percent",
                   passage="Operating margin fell -3.2 percent while") == (
        "3.2 is written as a negative in the passage")


def test_a_negative_quoted_as_written_is_negative():
    assert accepted_value(number_as_written="-3.2", scale="units", unit="percent",
                          passage="Operating margin fell -3.2 percent while") == -3.2


def test_the_end_of_a_range_stays_positive():
    assert accepted_value(number_as_written="12", scale="units", unit="percent",
                          passage="guidance ranges 10-12 percent.") == 12.0


def test_a_scale_the_text_contradicts_is_refused():
    assert refusal(scale="billions", passage=LICENSING) == "the passage says millions, not billions"


def test_a_scale_the_text_does_not_say_is_refused():
    assert refusal(number_as_written="11,697", scale="thousands", passage=TABLE_ROW) == (
        "the text does not say thousands; quote the heading that does in scale_passage")


def test_a_table_row_needs_the_heading_that_gives_its_scale():
    assert refusal(number_as_written="11,697", scale="millions", passage=TABLE_ROW) == (
        "the text does not say millions; quote the heading that does in scale_passage")
    assert accepted_value(number_as_written="11,697", scale="millions", passage=TABLE_ROW,
                          scale_passage=HEADING) == 11_697_000_000.0


def test_a_scale_passage_must_be_in_the_text():
    assert refusal(number_as_written="11,697", scale="millions", passage=TABLE_ROW,
                   scale_passage="(Dollars in millions)") == "the scale passage is not in the document"


def test_a_scale_passage_must_say_the_scale():
    assert refusal(number_as_written="11,697", scale="billions", passage=TABLE_ROW, scale_passage=HEADING) == (
        "the text does not say billions; quote the heading that does in scale_passage")


def test_an_abbreviated_scale_after_the_number_is_accepted():
    assert accepted_value(number_as_written="11.2", scale="billions",
                          passage="Cash reached $11.2B at year end.") == 11_200_000_000.0


def test_a_scaled_number_recorded_as_units_is_refused():
    assert refusal(scale="units") == "the passage says billions, not units"
    assert refusal(number_as_written="11.2", scale="units", passage="Cash reached $11.2B at year end.") == (
        "the passage says billions, not units")


def test_a_number_after_a_leading_dot_is_part_of_a_longer_number():
    dividend = "a quarterly dividend of $.25 per share"
    assert refusal(number_as_written="25", scale="units", unit="USD per share", passage=dividend) == (
        "25 does not appear in the passage")
    assert accepted_value(number_as_written=".25", scale="units", unit="USD per share", passage=dividend) == 0.25
    assert refusal(number_as_written="697", scale="millions", passage="Revenues rose 3 percent to $11,697 million.") == (
        "697 does not appear in the passage")


@pytest.mark.parametrize("passage", ["Net loss per share was ($0.14) and", "and adjusted loss $(0.14) versus",
                                     "versus ( 0.14 ) a year ago."])
def test_a_bracketed_negative_is_read_from_the_text(passage):
    assert per_share("0.14", passage) == "0.14 is written as a negative in the passage"
    assert per_share_value("(0.14)", passage) == -0.14
    assert per_share_value("-0.14", passage) == -0.14


def test_an_en_dash_or_a_spaced_minus_is_a_negative():
    def margin(number, passage):
        return refusal(number_as_written=number, scale="units", unit="percent", passage=passage)
    assert margin("3.2", "Margin moved –3.2 percent and") == "3.2 is written as a negative in the passage"
    assert accepted_value(number_as_written="-3.2", scale="units", unit="percent",
                          passage="Margin moved –3.2 percent and") == -3.2
    assert margin("3.2", "and then - 3.2 points.") == "3.2 is written as a negative in the passage"


def test_a_dash_after_a_letter_or_digit_is_not_a_minus():
    assert accepted_value(number_as_written="19", scale="units", unit="count",
                          passage="Supply recovered after COVID-19 disruptions.") == 19.0
    assert accepted_value(number_as_written="12", scale="units", unit="percent",
                          passage="guidance ranges 10-12 percent.") == 12.0


def test_a_negative_request_on_a_positive_text_is_refused():
    assert per_share("(0.14)", "Basic earnings were 0.14 per share last year.") == (
        "(0.14) is not written as a negative in the passage")


def test_a_bracket_on_the_previous_line_still_makes_a_negative():
    assert per_share("0.27", "0.27) per share in the year.") == "0.27 is written as a negative in the passage"


def test_the_scale_after_the_number_overrules_a_scale_word_elsewhere():
    assert refusal(scale="billions", passage="Segment revenue was $12.5 million, a billion-dollar goal.") == (
        "the passage says millions, not billions")


@pytest.mark.parametrize("passage, scale", [
    ("Backlog reached $12.5-billion in total.", "billions"),
    ("Debt fell to $12.5 mn this quarter.", "millions"),
    ("Cash rose to $12.5 bln this quarter.", "billions"),
])
def test_other_ways_of_writing_a_scale_are_recognised(passage, scale):
    assert refusal(scale="units", passage=passage) == f"the passage says {scale}, not units"
    assert accepted_value(scale=scale, passage=passage) == 12.5 * SCALES[scale]


def test_a_unit_that_starts_with_a_scale_letter_is_not_a_scale():
    assert accepted_value(number_as_written="12", scale="units", unit="count",
                          passage="Download speed of 12 Mbps on average.") == 12.0


def test_a_table_row_in_a_scaled_document_cannot_be_plain_dollars():
    assert refusal(number_as_written="11,697", scale="units", passage=TABLE_ROW) == TABLE_REASON
    assert refusal(number_as_written="11,697", scale="millions", passage=TABLE_ROW, scale_passage=HEADING) is None
    assert per_share_value("3.95", "Diluted earnings per share | 3.95 | 4.10") == 3.95


def test_a_passage_that_occurs_too_often_is_refused():
    assert refusal("1 " * 1_100, number_as_written="1", scale="millions", unit="count",
                   passage="1 1 1 1 1 1 1 1 1 1 1") == (
        "the passage occurs too many times to verify; quote a longer passage")


@pytest.mark.parametrize("passage", [
    "We expect revenue of $12.5 to $13.0 billion next year.",
    "Range A was $12.5-$13.0 billion and",
    "range B was $12.5–13.0 billion in total.",
])
def test_a_range_with_its_scale_at_the_end_cannot_be_plain_dollars(passage):
    assert refusal(scale="units", passage=passage) == MENTIONS.format("billions")
    assert accepted_value(scale="billions", passage=passage) == 12_500_000_000.0


def test_a_bracketed_figure_before_its_scale_word_needs_that_scale():
    passage = "The net loss was (12.5) million for the period."
    assert refusal(number_as_written="(12.5)", scale="units", passage=passage) == MENTIONS.format("millions")
    assert accepted_value(number_as_written="(12.5)", scale="millions", passage=passage) == -12_500_000.0


def test_a_percent_figure_beside_a_scale_word_is_accepted():
    assert accepted_value(number_as_written="12.5", scale="units", unit="percent",
                          passage="Its share of revenue was 12.5 percent of the $11 million total.") == 12.5


def test_a_count_without_a_scale_word_is_accepted():
    assert accepted_value(number_as_written="83,700", scale="units", unit="count",
                          passage="Employees numbered 83,700 at the end of the year.") == 83_700.0


def test_a_scale_word_inside_the_brackets_allows_either_sign():
    passage = "The net loss was ($12.5 million) in the year."
    assert accepted_value(scale="millions", passage=passage) == 12_500_000.0
    assert accepted_value(number_as_written="-12.5", scale="millions", passage=passage) == -12_500_000.0


@pytest.mark.parametrize("passage", ["Loss per share was (US$0.14) and", "and (¥0.14) and -US$0.14"])
def test_a_currency_prefix_inside_the_brackets_keeps_the_negative(passage):
    assert per_share("0.14", passage) == "0.14 is written as a negative in the passage"
    assert per_share_value("(0.14)", passage) == -0.14


def test_a_minus_before_a_currency_prefix_is_a_negative():
    assert per_share_value("-0.14", "(¥0.14) and -US$0.14 overall.") == -0.14


def test_a_share_count_in_a_scaled_table_cannot_be_a_plain_count():
    assert refusal(number_as_written="1,480.2", scale="units", unit="count", passage=SHARES_ROW) == TABLE_REASON
    assert accepted_value(number_as_written="1,480.2", scale="millions", unit="count", passage=SHARES_ROW,
                          scale_passage=HEADING) == 1_480_200_000.0


def test_a_percent_row_in_a_scaled_table_is_accepted_in_units():
    assert accepted_value(number_as_written="44.7", scale="units", unit="percent",
                          passage="Gross margin | 44.7% | 43.5%") == 44.7


def test_a_millions_of_dollars_heading_marks_a_scaled_table():
    text = "(Millions of U.S. dollars)\nRevenues | 11,697 | 12,500\n"
    assert refusal(text, number_as_written="11,697", scale="units", passage=TABLE_ROW) == TABLE_REASON


def test_non_ascii_lookalikes_of_scale_words_are_refused_without_error():
    assert refusal(scale="thousands", passage="Costs were 12.5 thouſand and then") == (
        "the text does not say thousands; quote the heading that does in scale_passage")
    assert refusal(scale="units", passage="and then 12.5 mİllion overall.") is not None


def test_digits_missing_from_a_frequent_passage_do_not_appear():
    assert refusal("1 " * 1_100, number_as_written="2", scale="units", unit="count",
                   passage="1 1 1 1 1 1 1 1 1 1 1") == "2 does not appear in the passage"


def test_a_positive_aside_in_brackets_with_a_scale_can_be_accepted():
    assert accepted_value(number_as_written="1.1", scale="billions",
                          passage="We repurchased 10.2 million shares ($1.1 billion) during the quarter.") == 1.1e9
    aside = "The remaining amount ($12.5 million) will be paid next year."
    assert accepted_value(scale="millions", passage=aside) == 12_500_000.0
    assert accepted_value(number_as_written="-12.5", scale="millions", passage=aside) == -12_500_000.0


def test_brackets_without_a_scale_stay_negative():
    assert per_share("0.14", "Net loss per share was ($0.14) and") == "0.14 is written as a negative in the passage"
    assert refusal(number_as_written="14", scale="units", passage="Interest expense was (14) for the year.") == (
        "14 is written as a negative in the passage")


def test_an_unscaled_table_row_needs_its_own_heading():
    def stores(**overrides):
        return refusal(number_as_written="1,018", scale="units", unit="count", passage=STORES_ROW, **overrides)
    assert stores() == TABLE_REASON
    assert accepted_value(number_as_written="1,018", scale="units", unit="count", passage=STORES_ROW,
                          scale_passage="NIKE Direct store count by region") == 1_018.0
    assert stores(scale_passage=HEADING) == TABLE_REASON
    assert stores(scale_passage="NIKE Direct store count by country") == "the scale passage is not in the document"


def test_a_compensation_row_is_accepted_in_dollars_under_its_heading():
    assert accepted_value(number_as_written="1,500,000", scale="units",
                          passage="Elliott Hill | 2026 | 1,500,000 | 25,000,000",
                          scale_passage="Summary Compensation Table") == 1_500_000.0


def test_a_currency_prefix_separated_by_a_space_keeps_the_negative():
    assert per_share("0.14", "Loss per share was (US $0.14) in total.") == (
        "0.14 is written as a negative in the passage")
    assert per_share_value("(0.14)", "Loss per share was (US $0.14) in total.") == -0.14
    assert per_share_value("0.14", "Adjusted earnings per share was $0.14 this year.") == 0.14


def test_only_currency_codes_count_as_a_spaced_currency_prefix():
    assert per_share_value("0.14", "Highlights – EPS $0.14 for the quarter") == 0.14
    assert per_share_value("0.14", "per share (EPS $0.14) rose") == 0.14
    assert per_share("0.14", "Loss per share was (US $0.14) in total.") == (
        "0.14 is written as a negative in the passage")
    assert per_share_value("(0.14)", "Loss per share was (US $0.14) in total.") == -0.14
    assert per_share_value("(0.14)", "Loss was (CAD $0.14) overall.") == -0.14
    assert accepted_value(number_as_written="5", scale="units", passage="– A $5 fee applies to each order") == 5.0
