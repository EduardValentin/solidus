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
    assert supports(Figure(2.1, "USD per share"), cited("EPS was $2.10."))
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


B = 1_000_000_000
M = 1_000_000
T = 1_000_000_000_000
CUR, PCT, PS, SC, BAD, AMB = "currency", "percent", "per_share", "scaled", "unreadable", "ambiguous"


@pytest.mark.parametrize("lines, expected", [
    (["Revenue reached $46.4 bn."], [("$46.4 bn", B, CUR)]),
    (["Revenue of $46,398 mn."], [("$46,398 mn", M, CUR)]),
    (["A $46.4-billion business."], [("$46.4-billion", B, CUR)]),
    (["Market cap of $1.2 trillion."], [("$1.2 trillion", T, CUR)]),
    (["Market cap of $1.2tn."], [("$1.2tn", T, CUR)]),
    (["Market cap of $1.2 trn."], [("$1.2 trn", T, CUR)]),
    (["Market cap of $1.2T."], [("$1.2T", T, CUR)]),
    (["Revenue was $46.4 billion¹."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4 billions²."], [("$46.4 billions", B, CUR)]),
    (["Revenue was $46.4  billion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4\tbillion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4\u2009billion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4\u202fbillion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4\u00a0billion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4–billion."], [("$46.4–billion", B, CUR)]),
    (["Revenue was $46.4—billion."], [("$46.4—billion", B, CUR)]),
    (["Revenue was **$46.4** billion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4 **billion**."], [("$46.4 billion", B, CUR)]),
    (["Revenue was __$46.4__ billion."], [("$46.4 billion", B, CUR)]),
    (["Revenue of $46.4 bil."], [("$46.4 bil", None, BAD)]),
    (["Revenue of $46.4-bil."], [("$46.4-bil", None, BAD)]),
    (["Revenue of $46 mil in all."], [("$46 mil", None, BAD)]),
    (["A $3 thou fee."], [("$3 thou", None, BAD)]),
    (["A $5 b deal."], [("$5 b", None, BAD)]),
    (["Revenue was $46.4 billon."], [("$46.4 billon", None, BAD)]),
    (["Revenue was $46.4 bilion."], [("$46.4 bilion", None, BAD)]),
    (["Revenue was $46.4 milion."], [("$46.4 milion", None, BAD)]),
    (["Revenue was $46.4 bns."], [("$46.4 bns", None, BAD)]),
    (["A $5 milestone payment."], [("$5 milestone", None, BAD)]),
    (["Guidance is between $1.5 and $2.0 billion."], [("$1.5 and $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance of $1.5—$2.0 billion."], [("$1.5—$2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5, $1.8 and $2.0 billion."],
     [("$1.5, $1.8 and $2.0 billion", B, CUR), ("$1.8 and $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5 and $2.0 billion."], [("$1.5 and $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5, $1.8, or $2.0 billion."], [("$1.5, $1.8, or $2.0 billion", B, CUR),
                                                  ("$1.8, or $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5 or $2.0 billion."], [("$1.5 or $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["From $1.5 to $2.0 bil."], [("$1.5 to $2.0 bil", None, BAD), ("$2.0 bil", None, BAD)]),
    (["Growth of 3, 4 and 5% by segment."], [("3, 4 and 5%", 1, PCT), ("4 and 5%", 1, PCT), ("5%", 1, PCT)]),
    (["EPS of $1.50 and revenue of $2.0 billion."], [("$1.50", 1, CUR), ("$2.0 billion", B, CUR)]),
    (["Margin rose from 40% in 2025 to 43%."], [("40%", 1, PCT), ("43%", 1, PCT)]),
    (["Revenue in 2025 and $5 billion later."], [("$5 billion", B, CUR)]),
    (["| Operating margin | (3.2)% |"], [("(3.2)%", 1, PCT)]),
    (["Net loss was $(1.2) billion."], [("$(1.2) billion", B, CUR)]),
    (["Operating income: $(2,100) million"], [("$(2,100) million", M, CUR)]),
    (["Net loss was ($1.2) billion."], [("($1.2) billion", B, CUR)]),
    (["Operating loss: ($2,100) million"], [("($2,100) million", M, CUR)]),
    (["A loss of ($0.14) per share."], [("($0.14) per share", 1, PS)]),
    (["A loss of ($1.2 billion)."], [("$1.2 billion", B, CUR)]),
    (["A margin of (3.2%)."], [("3.2%", 1, PCT)]),
    (["Buybacks (5 million shares) continued."], [("5 million", M, SC)]),
    (["Margin rose 3.5 per cent."], [("3.5 per cent", 1, PCT)]),
    (["Revenue was $46.4", "billion in fiscal 2026."], [("$46.4 billion", B, CUR)]),
    (["Guidance is $1.5 and", "$2.0 billion for the year."], [("$1.5 and $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Revenue was $46.4", "", "billion is a word."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "# billion"], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "- billion of it came later."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "| billion |"], [("$46.4", 1, CUR)]),
    (["The stock closed at $150 — $46 billion market cap."], [("$150", 1, CUR), ("$46 billion", B, CUR)]),
    (["The stock closed at $150 – $46 billion market cap."], [("$150 – $46 billion", B, CUR), ("$46 billion", B, CUR)]),
    (["FY2026 guidance: revenue of $46 – $48 billion and EPS of $2.10 – $2.30."],
     [("$46 – $48 billion", B, CUR), ("$48 billion", B, CUR), ("$2.10", 1, CUR), ("$2.30", 1, CUR)]),
    (["The board approved a dividend; revenue was $46 – $48 billion."],
     [("$46 – $48 billion", B, CUR), ("$48 billion", B, CUR)]),
    (["Margin 40 – 43%"], [("40 – 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Shares: 1,481 – 1,500 million"], [("1,481 – 1,500 million", M, SC), ("1,500 million", M, SC)]),
    (["Margin 40 \u2212 43%"], [("40 - 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40\u221243%"], [("40-43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40 \u2011 43%"], [("40 - 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40\u201043%"], [("40-43%", 1, PCT), ("43%", 1, PCT)]),
    (["Guidance of $1.5\u2212$2.0 billion."], [("$1.5-$2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance of $1.5 - $2.0 billion."], [("$1.5 - $2.0 billion", B, CUR), ("$2.0 billion", B, CUR)]),
    (["Guidance of $1.5 — $2.0 billion."], [("$1.5", 1, CUR), ("$2.0 billion", B, CUR)]),
    (["| FY2025 | $46.4 | $8.2 | $2.10 |"], [("$46.4", 1, CUR), ("$8.2", 1, CUR), ("$2.10", 1, CUR)]),
    (["Revenue (in billions): $46.4 and EPS: $2.10"], [("$46.4", 1, CUR), ("$2.10", 1, CUR)]),
    (["Revenue was $46.4 (billion)."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 in billions; EPS $2.10"], [("$46.4", 1, CUR), ("$2.10", 1, CUR)]),
    (["Revenue was $46.4 \u2212 billion."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 \u2011 billion."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4\u200bbillion."], [("$46.4billion", B, CUR)]),
    (["Revenue was $46.4\u00adbillion."], [("$46.4billion", B, CUR)]),
    (["\ufeffRevenue was $46.\u200c4 bil\u200dlion."], [("$46.4 billion", B, CUR)]),
    (["Revenue was $46.4 ~~billion~~."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 `billion`."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 <b>billion</b>."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 [billion](x)."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 G."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4 mio."], [("$46.4", 1, CUR)]),
    (["Revenue of $46.4 (in billions) funded a share repurchase."], [("$46.4", 1, CUR)]),
    (["Revenue was $5*3 billion."], [("$5", 1, CUR), ("3 billion", B, SC)]),
    (["Diluted EPS was $2.10 and $8.2 billion was returned to shareholders."],
     [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Diluted EPS was $2.10, and $8.2 billion went to buybacks."], [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Diluted EPS and free cash flow were $2.10 and $8.2 billion, respectively."],
     [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Diluted EPS was $2.10, or $8.2 billion in net income."], [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Diluted EPS was $2.10–$8.2 billion."], [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["EPS guidance: $2.05, $2.10 and $8.2 billion."],
     [("$2.05, $2.10", None, AMB), ("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Revenue was $1.25 and $1.31 billion."], [("$1.25 and $1.31 billion", B, CUR), ("$1.31 billion", B, CUR)]),
    (["EPS rose from $1.90 to $2.10."], [("$1.90", 1, CUR), ("$2.10", 1, CUR)]),
    (["Revenue was $1.25 and $1.31 billion and EPS was $2.10."],
     [("$1.25", None, AMB), ("$1.31 billion", B, CUR), ("$2.10", 1, CUR)]),
    (["EPS of $2.10–2.30"], [("$2.10", 1, CUR), ("2.30", 1, CUR)]),
    (["EPS of $2.10 to 2.30 and then 2.50."], [("$2.10", 1, CUR), ("2.30", 1, CUR)]),
    (["Revenue of $46 to 48 billion."], [("$46 to 48 billion", B, CUR), ("48 billion", B, SC)]),
    (["Revenue of $1.5-2.0 billion."], [("$1.5-2.0 billion", B, CUR), ("2.0 billion", B, SC)]),
    (["Revenue was $46 billion in 2025–2026."], [("$46 billion", B, CUR)]),
    (["Revenue rose $46 billion to 2026 levels."], [("$46 billion", B, CUR)]),
    (["Revenue was $5**3 billion."], [("$5", 1, CUR), ("3 billion", B, SC)]),
    (["Revenue was $5_3 billion."], [("$5", 1, CUR)]),
])
def test_every_way_a_figure_is_written_is_read_as_stated(lines, expected):
    figures = cited_figures(list(enumerate(lines, start=1)))

    assert [(figure.text, figure.scale, figure.kind) for figure in figures] == expected


def test_a_figure_continued_on_the_next_line_keeps_its_own_line_number():
    assert [f.line for f in cited_figures([(4, "Revenue was $46.4"), (5, "billion in fiscal 2026.")])] == [4]


def test_a_line_after_a_gap_in_the_numbering_is_not_a_continuation():
    assert [f.scale for f in cited_figures([(4, "Revenue was $46.4"), (9, "billion in fiscal 2026.")])] == [1]


@pytest.mark.parametrize("text", [
    "Revenue of $46.4 bil.", "A $3 thou fee.", "A $5 b deal.", "Revenue was $46.4 billon.", "Revenue was $46.4 bns.",
])
def test_a_currency_figure_whose_scale_cannot_be_read_is_never_supported(text):
    [figure] = cited_figures([(1, text)])

    assert not any(supports(Figure(float(figure.number) * factor, unit), figure)
                   for unit in ("USD", "USD per share", "shares", "count", "percent")
                   for factor in (1, 1_000, 1_000_000, 1_000_000_000))


def test_an_ordinary_word_after_a_currency_figure_leaves_it_in_dollars():
    assert read("A $5 fee and a $10 bonus.") == [
        ("$5", Decimal("5"), 0, 1, "currency"), ("$10", Decimal("10"), 0, 1, "currency")]


EPS = Figure(46.4, "USD per share")


@pytest.mark.parametrize("text", [
    "Revenue was $46.4.",
    "The stock closed at $46.4 — a record.",
    "EPS rose. Revenue was $46.4.",
    "Revenue was $46.4. Dividends rose.",
])
def test_plain_dollars_are_not_backed_by_a_per_share_figure_outside_a_sentence_about_per_share_amounts(text):
    plain = [figure for figure in cited_figures([(1, text)]) if figure.text == "$46.4"]

    assert plain and not supports(EPS, plain[0])
    assert supports(Figure(46.4, "USD"), plain[0])


@pytest.mark.parametrize("text", [
    "Earnings per share were $46.40.",
    "Earnings per diluted share were $46.40.",
    "Earnings per basic share were $46.40.",
    "eps was $46.40.",
    "The dividend was $46.40.",
    "Dividends came to $46.40.",
    "Revenue rose 3%. The DIVIDEND was $46.40!",
])
def test_plain_dollars_are_backed_by_a_per_share_figure_in_a_sentence_about_per_share_amounts(text):
    plain = cited_figures([(1, text)])[-1]

    assert plain.per_share_sentence and supports(EPS, plain)


def test_a_full_stop_inside_a_number_does_not_end_the_sentence():
    [plain] = cited_figures([(1, "EPS rose 3.5 times to $46.40 this year.")])[-1:]

    assert supports(EPS, plain)


def test_a_row_of_an_analysts_table_takes_its_per_share_context_from_the_header():
    lines = ["Intro.", "| Year | Earnings per share |", "| --- | --- |", "| FY2025 | $46.40 |", "",
             "| Year | Revenue |", "| --- | --- |", "| FY2025 | $46.40 |"]

    first, second = cited_figures(list(enumerate(lines, start=1)))

    assert (first.line, supports(EPS, first)) == (4, True)
    assert (second.line, supports(EPS, second)) == (8, False)


def test_a_figure_with_a_scale_is_unaffected_by_the_per_share_rule():
    assert supports(Figure(46_400_000_000.0, "USD"), cited("Revenue was $46.4 billion."))


@pytest.mark.parametrize("text", [
    "EPS rose and revenue was $46.4.",
    "EPS rose and revenue was $46.",
    "| Year | Revenue ($B) | Diluted EPS |\n| FY2025 | $46.4 | $2.10 |",
])
def test_plain_dollars_not_written_to_the_cent_are_never_a_per_share_figure(text):
    figures = cited_figures(list(enumerate(text.split("\n"), start=1)))
    plain = next(figure for figure in figures if figure.text in ("$46.4", "$46"))

    assert plain.per_share_sentence
    assert not supports(Figure(float(plain.number), "USD per share"), plain)


def test_plain_dollars_written_to_the_cent_are_a_per_share_figure_only_in_a_per_share_sentence():
    assert supports(Figure(2.1, "USD per share"), cited("EPS was $2.10."))
    assert not supports(Figure(2.1, "USD per share"), cited("Revenue was $2.10."))
    assert supports(Figure(2.1, "USD"), cited("Revenue was $2.10."))


def test_a_per_share_mark_after_the_number_needs_no_cents():
    assert supports(Figure(2.1, "USD per share"), cited("It earned $2.1 per share."))
    assert supports(Figure(2.1, "USD per share"), cited("It earned $2.1 a share."))


def test_a_share_repurchase_does_not_make_a_sentence_about_per_share_amounts():
    [figure] = cited_figures([(1, "Revenue of $2.10 (in billions) funded a share repurchase.")])

    assert not figure.per_share_sentence
    assert not supports(Figure(2.1, "USD per share"), figure)


def test_an_amount_that_could_be_per_share_or_scaled_is_never_supported():
    first, _ = cited_figures([(1, "Diluted EPS was $2.10 and $8.2 billion was returned to shareholders.")])

    assert not any(supports(Figure(value, unit), first)
                   for value in (2.1, 2_100_000_000.0, 2_104_000_000.0) for unit in ("USD", "USD per share"))


def test_amounts_to_the_cent_with_nothing_to_share_are_per_share_figures():
    for figure, value in zip(cited_figures([(1, "EPS rose from $1.90 to $2.10.")]), (1.9, 2.1)):
        assert supports(Figure(value, "USD per share"), figure)


def test_the_second_number_of_a_range_takes_the_currency_sign_of_the_first():
    _, second = cited_figures([(1, "EPS of $2.10–2.30.")])

    assert supports(Figure(2.3, "USD per share"), second)
