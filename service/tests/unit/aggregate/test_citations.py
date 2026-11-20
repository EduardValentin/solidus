from decimal import Decimal

import pytest

from research_data.aggregate.citations import CitedFigure, cited_figures, supports
from research_data.aggregate.tables.model import Figure


def read(text: str) -> list[tuple[str, Decimal, int, int, str]]:
    return [(c.text, c.number, c.decimals, c.scale, c.kind) for c in cited_figures([(1, text)])]


def cited(text: str) -> CitedFigure:
    [figure] = cited_figures([(1, text)])
    return figure


def test_a_figure_is_read_with_its_scale_and_precision():
    [cited] = cited_figures([(3, "Revenue was $46.4 billion in fiscal 2026.")])

    assert (cited.number, cited.decimals, cited.scale, cited.kind) == (Decimal("46.4"), 1, 1_000_000_000, "currency")
    assert (cited.line, cited.text) == (3, "$46.4 billion")


def test_percent_per_share_and_scaled_figures_are_read():
    assert read("Gross margin was 42.9%.") == [("42.9%", Decimal("42.9"), 1, 1, "percent")]
    assert read("Margin rose 3 percent.") == [("3 percent", Decimal("3"), 0, 1, "percent")]
    assert read("Earnings were $2.10 per share.") == [("$2.10 per share", Decimal("2.10"), 2, 1, "per_share")]
    assert read("It paid $0.52 a share.") == [("$0.52 a share", Decimal("0.52"), 2, 1, "per_share")]
    assert read("Earnings were $2.10 per diluted share.") == [
        ("$2.10 per diluted share", Decimal("2.10"), 2, 1, "per_share")]
    assert read("There were 1,481 million shares.") == [
        ("1,481 million", Decimal("1481"), 0, 1_000_000, "scaled")]
    assert read("Cash was $4,754M.") == [("$4,754M", Decimal("4754"), 0, 1_000_000, "currency")]
    assert read("Debt was $3.1bn and 250K units shipped.") == [
        ("$3.1bn", Decimal("3.1"), 1, 1_000_000_000, "currency"),
        ("250K", Decimal("250"), 0, 1_000, "scaled")]
    assert read("A plain $450 fee.") == [("$450", Decimal("450"), 0, 1, "currency")]


def test_a_range_shares_the_scale_of_its_second_number():
    assert read("Guidance is $1.5 to $2.0 billion.") == [
        ("$1.5 to $2.0 billion", Decimal("1.5"), 1, 1_000_000_000, "currency"),
        ("$2.0 billion", Decimal("2.0"), 1, 1_000_000_000, "currency")]
    assert [figure[3] for figure in read("Guidance is $1.5-$2.0 billion.")] == [1_000_000_000] * 2
    assert [figure[4] for figure in read("Growth of 3% to 5%.")] == ["percent"] * 2
    assert read("Growth of 3 to 5%.") == [
        ("3 to 5%", Decimal("3"), 0, 1, "percent"), ("5%", Decimal("5"), 0, 1, "percent")]
    assert [figure[4] for figure in read("Earnings of $1.50 to $1.60 per share.")] == ["per_share"] * 2


def test_a_year_before_a_range_word_is_not_a_cited_figure():
    assert read("Margin rose from 40% in 2025 to 43% in 2026.") == [
        ("40%", Decimal("40"), 0, 1, "percent"), ("43%", Decimal("43"), 0, 1, "percent")]


@pytest.mark.parametrize("text", [
    "In fiscal 2026 the company had three segments.",
    "See the 10-K and the 8-K for 2026.",
    "Source: https://x.com/2026/q1 and www.example.com/5%",
    "In FY2026Q2 the Q3 results came out on March 3, 2026.",
    "Sales rose 12 units, 1,481 in all.",
    "After the 2026 M&A wave, version 1.2.3 shipped.",
])
def test_years_counts_and_addresses_are_not_cited_figures(text):
    assert cited_figures([(1, text)]) == []


def test_front_matter_and_code_are_not_read():
    lines = [
        "---", "price: $46.4 billion", "---", "Revenue was $1 billion.",
        "```", "margin = 42.9%", "```", "~~~~python", "x = '$5 million'", "~~~~", "Margin was 5%.",
    ]

    figures = cited_figures(list(enumerate(lines, start=1)))

    assert [(figure.line, figure.text) for figure in figures] == [(4, "$1 billion"), (11, "5%")]


def test_an_unclosed_fence_or_front_matter_hides_nothing():
    assert [f.line for f in cited_figures([(1, "---"), (2, "Revenue was $1 billion.")])] == [2]
    assert [f.line for f in cited_figures([(1, "```"), (2, "Revenue was $1 billion.")])] == [2]


def test_a_dash_line_after_the_first_line_is_not_front_matter():
    figures = cited_figures([(1, "# Title"), (2, "---"), (3, "Revenue was $1 billion."), (4, "---")])

    assert [f.line for f in figures] == [3]


def test_a_table_figure_supports_a_citation_at_another_scale():
    assert supports(Figure(46_398_000_000.0, "USD"), cited("$46.4 billion"))
    assert not supports(Figure(46_398_000_000.0, "USD"), cited("$46.5 billion"))
    assert supports(Figure(46_398_000_000.0, "USD"), cited("$46,398 million"))
    assert supports(Figure(1_481_200_000.0, "shares"), cited("1,481 million shares"))


def test_a_loss_is_supported_by_a_negative_figure():
    assert supports(Figure(-1_200_000_000.0, "USD"), cited("a loss of $1.2 billion"))


def test_a_percentage_is_never_supported_by_an_amount():
    assert not supports(Figure(42.9, "USD"), cited("42.9%"))
    assert not supports(Figure(42.9, "percent"), cited("$42.9"))
    assert not supports(Figure(2.1, "USD"), cited("$2.10 per share"))
    assert supports(Figure(2.1, "USD per share"), cited("$2.10"))
    assert not supports(Figure(42.9, "ratio"), cited("42.9 million"))
    assert supports(Figure(42_900_000.0, "count"), cited("42.9 million"))


def test_a_figure_on_the_rounding_boundary_is_supported_either_way():
    assert supports(Figure(42.95, "percent"), cited("42.9%"))
    assert supports(Figure(42.95, "percent"), cited("43.0%"))
    assert not supports(Figure(42.95, "percent"), cited("43.1%"))
    assert not supports(Figure(42.95, "percent"), cited("42.8%"))


def test_a_citation_with_fewer_decimals_tolerates_more():
    assert supports(Figure(42.6, "percent"), cited("43%"))
    assert not supports(Figure(42.4, "percent"), cited("43%"))


@pytest.mark.parametrize("text, written, scale", [
    ("Revenue reached $46.4 bn.", "$46.4 bn", 1_000_000_000),
    ("Revenue of $46,398 mn.", "$46,398 mn", 1_000_000),
    ("A $46.4-billion business.", "$46.4-billion", 1_000_000_000),
    ("Market cap of $1.2 trillion.", "$1.2 trillion", 1_000_000_000_000),
    ("Market cap of $1.2tn.", "$1.2tn", 1_000_000_000_000),
    ("Market cap of $1.2T.", "$1.2T", 1_000_000_000_000),
    ("Market cap of $1.2 trn.", "$1.2 trn", 1_000_000_000_000),
    ("Revenue was $46.4 billion¹.", "$46.4 billion", 1_000_000_000),
    ("Revenue was $46.4 billions².", "$46.4 billions", 1_000_000_000),
])
def test_a_scale_is_read_in_each_way_it_is_written(text, written, scale):
    [figure] = cited_figures([(1, text)])

    assert (figure.text, figure.scale, figure.kind) == (written, scale, "currency")


@pytest.mark.parametrize("text, written", [
    ("Revenue of $46.4 bil.", "$46.4 bil"),
    ("Revenue of $46.4-bil.", "$46.4-bil"),
    ("Revenue of $46 mil in all.", "$46 mil"),
    ("A $3 thou fee.", "$3 thou"),
    ("A $5 b deal.", "$5 b"),
])
def test_a_currency_figure_whose_scale_cannot_be_read_is_never_supported(text, written):
    [figure] = cited_figures([(1, text)])

    assert (figure.text, figure.kind) == (written, "unreadable")
    assert not any(supports(Figure(float(figure.number) * factor, unit), figure)
                   for unit in ("USD", "USD per share", "shares", "count", "percent")
                   for factor in (1, 1_000, 1_000_000, 1_000_000_000))


def test_an_ordinary_word_after_a_currency_figure_leaves_it_in_dollars():
    assert read("A $5 milestone payment and a $10 bonus.") == [
        ("$5", Decimal("5"), 0, 1, "currency"), ("$10", Decimal("10"), 0, 1, "currency")]


def test_a_range_written_with_between_or_an_em_dash_shares_the_scale_of_its_second_number():
    for text in ("Guidance is between $1.5 and $2.0 billion.", "Guidance of $1.5—$2.0 billion."):
        first, second = cited_figures([(1, text)])
        assert (first.scale, second.scale) == (1_000_000_000, 1_000_000_000)
        assert not supports(Figure(1.5, "USD per share"), first)


def test_a_figure_unreadable_at_the_end_of_a_range_makes_the_range_unreadable():
    assert [f.kind for f in cited_figures([(1, "From $1.5 to $2.0 bil.")])] == ["unreadable"] * 2


@pytest.mark.parametrize("text, expected", [
    ("| Operating margin | (3.2)% |", ("(3.2)%", Decimal("3.2"), 1, 1, "percent")),
    ("Net loss was $(1.2) billion.", ("$(1.2) billion", Decimal("1.2"), 1, 1_000_000_000, "currency")),
    ("Operating income: $(2,100) million", ("$(2,100) million", Decimal("2100"), 0, 1_000_000, "currency")),
    ("A loss of ($1.2 billion).", ("$1.2 billion", Decimal("1.2"), 1, 1_000_000_000, "currency")),
    ("A margin of (3.2%).", ("3.2%", Decimal("3.2"), 1, 1, "percent")),
    ("Buybacks (5 million shares) continued.", ("5 million", Decimal("5"), 0, 1_000_000, "scaled")),
])
def test_a_negative_in_brackets_is_read_with_its_mark_outside_them(text, expected):
    assert read(text) == [expected]


def test_per_cent_in_two_words_is_a_percent():
    assert read("Margin rose 3.5 per cent.") == [("3.5 per cent", Decimal("3.5"), 1, 1, "percent")]


@pytest.mark.parametrize("text, scales", [
    ("Guidance is $1.5, $1.8 and $2.0 billion.", [1_000_000_000] * 3),
    ("Guidance is $1.5 and $2.0 billion.", [1_000_000_000] * 2),
    ("Guidance is $1.5, $1.8, or $2.0 billion.", [1_000_000_000] * 3),
    ("Guidance is $1.5 or $2.0 billion.", [1_000_000_000] * 2),
])
def test_figures_joined_in_a_list_share_the_scale_written_once(text, scales):
    assert [figure.scale for figure in cited_figures([(1, text)])] == scales


def test_figures_joined_in_a_list_share_the_percent_sign_written_once():
    assert [(f.text, f.kind) for f in cited_figures([(1, "Growth of 3, 4 and 5% by segment.")])] == [
        ("3, 4 and 5%", "percent"), ("4 and 5%", "percent"), ("5%", "percent")]


def test_a_figure_separated_by_other_words_keeps_its_own_scale():
    assert read("EPS of $1.50 and revenue of $2.0 billion.") == [
        ("$1.50", Decimal("1.50"), 2, 1, "currency"),
        ("$2.0 billion", Decimal("2.0"), 1, 1_000_000_000, "currency")]


def test_a_year_in_a_list_does_not_take_the_next_figures_mark():
    assert [f.text for f in cited_figures([(1, "Margin rose from 40% in 2025 to 43%.")])] == ["40%", "43%"]
    assert [f.text for f in cited_figures([(1, "Revenue in 2025 and $5 billion later.")])] == ["$5 billion"]
