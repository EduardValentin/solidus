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
