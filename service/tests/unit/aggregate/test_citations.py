from decimal import Decimal

import pytest

from research_data.aggregate.citations import CitedFigure, cited_figures, supports
from research_data.aggregate.tables.model import Figure


def read(text: str) -> list[tuple[str, Decimal, int, int, str]]:
    return [(c.text, c.number, c.decimals, c.scale, c.kind) for c in cited_figures([(1, text)])]


def cited(text: str) -> CitedFigure:
    [figure] = cited_figures([(1, text)])
    return figure


def paragraph(*lines: str) -> list[CitedFigure]:
    return cited_figures(list(enumerate(lines, start=1)))


def named(figures: list[CitedFigure], text: str) -> CitedFigure:
    [figure] = [figure for figure in figures if figure.text == text]
    return figure


def supported_by_any(figure: CitedFigure) -> bool:
    return any(supports(Figure(float(figure.number) * factor, unit), figure)
               for unit in ("USD", "USD per share", "shares", "count", "percent")
               for factor in (1, 1_000, 1_000_000, 1_000_000_000))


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


def test_a_range_shares_its_percent_sign_and_never_its_scale_or_per_share_mark():
    assert [figure[4] for figure in read("Growth of 3% to 5%.")] == ["percent"] * 2
    assert read("Growth of 3 to 5%.") == [
        ("3 to 5%", Decimal("3"), 0, 1, "percent"), ("5%", Decimal("5"), 0, 1, "percent")]
    assert read("Guidance is $1.5 to $2.0 billion.") == [
        ("$1.5", Decimal("1.5"), 1, None, "ambiguous"),
        ("$2.0 billion", Decimal("2.0"), 1, 1_000_000_000, "currency")]
    assert [figure[4] for figure in read("Guidance is $1.5-$2.0 billion.")] == ["ambiguous", "currency"]
    assert [figure[4] for figure in read("Earnings of $1.50 to $1.60 per share.")] == ["currency", "per_share"]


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
    (["Guidance is between $1.5 and $2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance of $1.5—$2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5, $1.8 and $2.0 billion."],
     [("$1.5", None, AMB), ("$1.8", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5 and $2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5, $1.8, or $2.0 billion."],
     [("$1.5", None, AMB), ("$1.8", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance is $1.5 or $2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["From $1.5 to $2.0 bil."], [("$1.5", None, AMB), ("$2.0 bil", None, BAD)]),
    (["Volumes of between 5 and 8 million units."], [("5", None, AMB), ("8 million", M, SC)]),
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
    (["Guidance is $1.5 and", "$2.0 billion for the year."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Gross margin held at 43", "% of revenue."], [("43 %", 1, PCT)]),
    (["It paid $0.52", "per share in dividends."], [("$0.52 per share", 1, PS)]),
    (["Revenue was $46.4", "", "billion is a word."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "# billion"], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "- billion of it came later."], [("$46.4", 1, CUR)]),
    (["Revenue was $46.4", "| billion |"], [("$46.4", 1, CUR)]),
    (["The stock closed at $150 — $46 billion market cap."], [("$150", 1, CUR), ("$46 billion", B, CUR)]),
    (["The stock closed at $150 – $46 billion market cap."], [("$150", None, AMB), ("$46 billion", B, CUR)]),
    (["FY2026 guidance: revenue of $46 – $48 billion and EPS of $2.10 – $2.30."],
     [("$46", None, AMB), ("$48 billion", B, CUR), ("$2.10", 1, CUR), ("$2.30", 1, CUR)]),
    (["The board approved a dividend; revenue was $46 – $48 billion."],
     [("$46", None, AMB), ("$48 billion", B, CUR)]),
    (["Margin 40 – 43%"], [("40 – 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Shares: 1,481 – 1,500 million"], [("1,481", None, AMB), ("1,500 million", M, SC)]),
    (["Margin 40 \u2212 43%"], [("40 - 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40\u221243%"], [("40-43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40 \u2011 43%"], [("40 - 43%", 1, PCT), ("43%", 1, PCT)]),
    (["Margin 40\u201043%"], [("40-43%", 1, PCT), ("43%", 1, PCT)]),
    (["Guidance of $1.5\u2212$2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
    (["Guidance of $1.5 - $2.0 billion."], [("$1.5", None, AMB), ("$2.0 billion", B, CUR)]),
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
     [("$2.05", None, AMB), ("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Revenue was $1.25 and $1.31 billion."], [("$1.25", None, AMB), ("$1.31 billion", B, CUR)]),
    (["For FY2025, diluted EPS and free cash flow were", "$2.10 and $8.2B, respectively, both records."],
     [("$2.10", None, AMB), ("$8.2B", B, CUR)]),
    (["Diluted EPS and FCF were $2.10 vs. $1.95 and $8.2B vs. $7.1B."],
     [("$2.10", 1, CUR), ("$1.95", None, AMB), ("$8.2B", B, CUR), ("$7.1B", B, CUR)]),
    (["EPS (excl. one-offs) was $2.10, and $8.2 billion went to buybacks."],
     [("$2.10", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Earnings per common share were $2.10."], [("$2.10", 1, CUR)]),
    (["It earned $2.10 per common share and paid $0.52 per ordinary share."],
     [("$2.10 per common share", 1, PS), ("$0.52 per ordinary share", 1, PS)]),
    (["Diluted EPS for the year was", "$2.10."], [("$2.10", 1, CUR)]),
    (["EPS rose from $1.90 to $2.10."], [("$1.90", 1, CUR), ("$2.10", 1, CUR)]),
    (["Revenue was $1.25 and $1.31 billion and EPS was $2.10."],
     [("$1.25", None, AMB), ("$1.31 billion", B, CUR), ("$2.10", 1, CUR)]),
    (["EPS of $2.10–2.30"], [("$2.10", 1, CUR), ("2.30", 1, CUR)]),
    (["EPS of $2.10 to 2.30 and then 2.50."], [("$2.10", 1, CUR), ("2.30", 1, CUR)]),
    (["Revenue of $46 to 48 billion."], [("$46", None, AMB), ("48 billion", B, CUR)]),
    (["Revenue of $1.5-2.0 billion."], [("$1.5", None, AMB), ("2.0 billion", B, CUR)]),
    (["Revenue of $46 to 48 bil."], [("$46", None, AMB), ("48 bil", None, BAD)]),
    (["Revenue was $46 billion in 2025–2026."], [("$46 billion", B, CUR)]),
    (["Revenue rose $46 billion to 2026 levels."], [("$46 billion", B, CUR)]),
    (["Revenue was $5**3 billion."], [("$5", 1, CUR), ("3 billion", B, SC)]),
    (["Revenue was $5_3 billion."], [("$5", 1, CUR)]),
    (["Revenue was $46.4 _billion_."], [("$46.4 billion", B, CUR)]),
    (["Net income of **$8.2** billion; EPS of **$2.10**; margin of **17.7**%."],
     [("$8.2 billion", B, CUR), ("$2.10", 1, CUR), ("17.7%", 1, PCT)]),
    (["A 5-percent stake cost $1.2-billion."], [("5-percent", 1, PCT), ("$1.2-billion", B, CUR)]),
    (["Net loss was $(1.2) billion, or $(0.85) per share, versus net income of $0.4 billion."],
     [("$(1.2) billion", B, CUR), ("$(0.85) per share", 1, PS), ("$0.4 billion", B, CUR)]),
    (["Segments: Cloud $21.3B (+18%), Devices $14.9B (-3%)."],
     [("$21.3B", B, CUR), ("18%", 1, PCT), ("$14.9B", B, CUR), ("3%", 1, PCT)]),
    (["Dividends were $2.50 B in total, or $0.52 a share."], [("$2.50 B", None, BAD), ("$0.52 a share", 1, PS)]),
    (["Revenue was $41.9, $44.1 and $46.4bn over three years; EPS was $1.80, $1.95 and $2.10."],
     [("$41.9", None, AMB), ("$44.1", None, AMB), ("$46.4bn", B, CUR),
      ("$1.80", 1, CUR), ("$1.95", 1, CUR), ("$2.10", 1, CUR)]),
    (["Shares outstanding fell from 1,512 to 1,481 million, a 2.1% drop."],
     [("1,512", None, AMB), ("1,481 million", M, SC), ("2.1%", 1, PCT)]),
    (["The company guided FY2026 revenue to $48–50 billion and EPS to $2.30–2.45."],
     [("$48", None, AMB), ("50 billion", B, CUR), ("$2.30", 1, CUR), ("2.45", 1, CUR)]),
    (["EPS of $2.10–2.30 and $8.2 billion of buybacks."],
     [("$2.10", None, AMB), ("2.30", None, AMB), ("$8.2 billion", B, CUR)]),
    (["Revenue of $5-6 billion and a margin of 40-45%, with EPS of $2-$3."],
     [("$5", None, AMB), ("6 billion", B, CUR), ("40-45%", 1, PCT), ("45%", 1, PCT), ("$2", 1, CUR), ("$3", 1, CUR)]),
    (["Analysts expect EPS of $2.30/share on revenue of ~$48bn (range: $47.5–$48.6bn)."],
     [("$2.30", 1, CUR), ("$48bn", B, CUR), ("$47.5", None, AMB), ("$48.6bn", B, CUR)]),
    (["Between $2.05 and $2.15 per share, or $8.0 and $8.4 billion."],
     [("$2.05", 1, CUR), ("$2.15 per share", 1, PS), ("$8.0", None, AMB), ("$8.4 billion", B, CUR)]),
    (["EPS: $2.10 (2024: $1.95) - $8.2 billion returned"],
     [("$2.10", 1, CUR), ("$1.95", 1, CUR), ("$8.2 billion", B, CUR)]),
    (["Revenue rose to $46.4 billion from 44.1, and EPS to $2.10 from 1.95."],
     [("$46.4 billion", B, CUR), ("$2.10", 1, CUR)]),
    (["Revenue of $46.4 billion to 48 billion; EPS $2.10 per share to 2.30."],
     [("$46.4 billion", B, CUR), ("48 billion", B, SC), ("$2.10 per share", 1, PS)]),
    (["On March 3, 2025, $5 billion of notes were issued at 4.5%."], [("$5 billion", B, CUR), ("4.5%", 1, PCT)]),
    (["Management expects margins of 42", "to 44% and revenue growth of 8 to", "10 percent next year."],
     [("42 to 44%", 1, PCT), ("44%", 1, PCT), ("8 to 10 percent", 1, PCT), ("10 percent", 1, PCT)]),
    (["> Diluted EPS came in at", "> $2.10, with revenue of $46.40", "> billion."],
     [("$2.10", 1, CUR), ("$46.40 billion", B, CUR)]),
    (["- Revenue: $46.4", "  billion", "- EPS: $2.10", "- Dividend: $0.52/share"],
     [("$46.4 billion", B, CUR), ("$2.10", 1, CUR), ("$0.52", 1, CUR)]),
    (["| Segment | Revenue |", "|---|---|", "| Cloud | $21.3B |", "Total revenue was $46.40", "billion."],
     [("$21.3B", B, CUR), ("$46.40 billion", B, CUR)]),
])
def test_every_way_a_figure_is_written_is_read_as_stated(lines, expected):
    figures = cited_figures(list(enumerate(lines, start=1)))

    assert [(figure.text, figure.scale, figure.kind) for figure in figures] == expected


def test_a_figure_continued_on_the_next_line_keeps_its_own_line_number():
    assert [f.line for f in cited_figures([(4, "Revenue was $46.4"), (5, "billion in fiscal 2026.")])] == [4]


def test_a_line_after_a_gap_in_the_numbering_is_not_a_continuation():
    assert [f.scale for f in cited_figures([(4, "Revenue was $46.4"), (9, "billion in fiscal 2026.")])] == [1]


def test_each_figure_of_a_wrapped_paragraph_carries_the_line_it_starts_on():
    figures = cited_figures([(7, "Revenue was $46.4 billion and gross margin"), (8, "was 42.9%, while diluted EPS"),
                             (9, "was $2.10.")])

    assert [(figure.line, figure.text) for figure in figures] == [(7, "$46.4 billion"), (8, "42.9%"), (9, "$2.10")]


def test_an_amount_before_a_scaled_one_on_the_next_line_is_never_supported():
    first, second = paragraph("For FY2025, diluted EPS and free cash flow were",
                              "$2.10 and $8.2B, respectively, both records.")

    assert (first.line, first.kind, second.line) == (2, "ambiguous", 2)
    assert not supported_by_any(first)
    assert supports(Figure(8_200_000_000.0, "USD"), second)


def test_per_share_wording_on_one_line_counts_for_a_figure_on_the_next():
    [figure] = paragraph("Diluted EPS for the year was", "$2.10.")

    assert figure.line == 2
    assert supports(Figure(2.1, "USD per share"), figure)


@pytest.mark.parametrize("lines", [
    ["Diluted EPS rose.", "", "The price was $2.10."],
    ["# Diluted EPS", "The price was $2.10."],
    ["- Diluted EPS rose", "- The price was $2.10."],
    ["| Diluted EPS |", "The price was $2.10."],
    ["Diluted EPS rose", "===", "The price was $2.10."],
    ["Diluted EPS rose. The price", "was $2.10."],
])
def test_per_share_wording_in_another_paragraph_or_sentence_does_not_count(lines):
    [figure] = paragraph(*lines)

    assert not supports(Figure(2.1, "USD per share"), figure)
    assert supports(Figure(2.1, "USD"), figure)


def test_a_list_item_owns_its_continuation_lines():
    figures = paragraph("- Diluted EPS for the year", "  was $2.10 against", "- revenue of $46.4", "  billion.")

    assert [(figure.line, figure.text, figure.scale) for figure in figures] == [
        (2, "$2.10", 1), (3, "$46.4 billion", 1_000_000_000)]
    assert supports(Figure(2.1, "USD per share"), figures[0])


def test_a_quoted_paragraph_is_read_as_a_paragraph():
    figures = paragraph("> Revenue was $2.10", "> billion and EPS rose.")

    assert [(figure.text, figure.scale) for figure in figures] == [("$2.10 billion", 1_000_000_000)]


@pytest.mark.parametrize("text", [
    "Diluted EPS was $2.10 vs. $1.95 a year ago.",
    "EPS (excl. one-offs) was $2.10.",
    "EPS (incl. a gain of 3%) was $2.10.",
    "Diluted EPS rose 12% to $2.10!",
])
def test_an_abbreviation_does_not_end_the_sentence(text):
    assert supports(Figure(2.1, "USD per share"), named(cited_figures([(1, text)]), "$2.10"))


def test_the_amounts_of_a_comparison_are_each_read_by_their_own_marks():
    figures = cited_figures([(1, "Diluted EPS and FCF were $2.10 vs. $1.95 and $8.2B vs. $7.1B.")])

    assert supports(Figure(2.1, "USD per share"), named(figures, "$2.10"))
    assert not supported_by_any(named(figures, "$1.95"))
    assert supports(Figure(8_200_000_000.0, "USD"), named(figures, "$8.2B"))
    assert not supports(Figure(8.2, "USD per share"), named(figures, "$8.2B"))
    assert supports(Figure(7_100_000_000.0, "USD"), named(figures, "$7.1B"))


def test_an_amount_before_a_comma_and_a_scaled_amount_is_never_supported():
    first, _ = cited_figures([(1, "EPS (excl. one-offs) was $2.10, and $8.2 billion went to buybacks.")])

    assert first.kind == "ambiguous" and not supported_by_any(first)


def test_an_amount_after_an_amount_with_a_scale_is_not_joined_to_it():
    assert read("Revenue rose from $46 billion to 48 this year.") == [
        ("$46 billion", Decimal("46"), 0, 1_000_000_000, "currency")]


def test_an_amount_before_a_percentage_keeps_its_own_reading():
    assert read("Diluted EPS was $2.10, 12% higher.") == [
        ("$2.10", Decimal("2.10"), 2, 1, "currency"), ("12%", Decimal("12"), 0, 1, "percent")]


@pytest.mark.parametrize("text", [
    "Revenue of $46.4 bil.", "A $3 thou fee.", "A $5 b deal.", "Revenue was $46.4 billon.", "Revenue was $46.4 bns.",
])
def test_a_currency_figure_whose_scale_cannot_be_read_is_never_supported(text):
    [figure] = cited_figures([(1, text)])

    assert not supported_by_any(figure)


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


def test_a_row_of_an_analysts_table_takes_its_per_share_context_from_its_own_label_too():
    figures = paragraph("| Metric | FY2024 | FY2025 |", "| --- | --- | --- |",
                        "| Revenue ($B) | $44.10 | $46.40 |", "| Diluted EPS | $1.95 | $2.10 |")

    assert [(f.line, f.text, supports(Figure(float(f.number), "USD per share"), f)) for f in figures] == [
        (3, "$44.10", False), (3, "$46.40", False), (4, "$1.95", True), (4, "$2.10", True)]


def test_a_sentence_ends_only_before_an_uppercase_letter():
    after_a_capital = cited("Diluted EPS was strong. The closing price was $46.40.")
    after_a_currency_sign = cited("Diluted EPS was strong. $46.40 was the closing price.")

    assert not after_a_capital.per_share_sentence
    assert after_a_currency_sign.per_share_sentence


def test_a_currency_amount_with_a_scale_is_supported_by_a_dollar_figure_only():
    for text, value in (("Dividends were $46.40 billion.", 46_400_000_000.0), ("EPS: $46.40K.", 46_400.0)):
        figure = cited(text)

        assert figure.per_share_sentence
        assert supports(Figure(value, "USD"), figure)
        assert not any(supports(Figure(value, unit), figure)
                       for unit in ("USD per share", "shares", "count", "percent"))


def test_a_scaled_figure_with_no_currency_sign_is_supported_by_dollars_shares_and_counts():
    figure = cited("EPS rose on 46.40 million of them.")

    assert all(supports(Figure(46_400_000.0, unit), figure) for unit in ("USD", "shares", "count"))
    assert not any(supports(Figure(46_400_000.0, unit), figure) for unit in ("USD per share", "percent"))


def test_a_percentage_and_a_per_share_figure_are_each_supported_in_their_own_unit_only():
    percent, per_share = cited("EPS margin of 2.10%."), cited("It earned $2.10 per ordinary share.")

    assert [unit for unit in ("USD", "USD per share", "shares", "count", "percent")
            if supports(Figure(2.1, unit), percent)] == ["percent"]
    assert [unit for unit in ("USD", "USD per share", "shares", "count", "percent")
            if supports(Figure(2.1, unit), per_share)] == ["USD per share"]


@pytest.mark.parametrize("wording", [
    "per share", "per diluted share", "per basic share", "per common share", "per ordinary share",
    "EPS", "dividend", "dividends", "Per Share", "eps", "DIVIDENDS",
])
def test_each_per_share_wording_makes_a_sentence_about_per_share_amounts(wording):
    assert supports(Figure(2.1, "USD per share"), cited(f"The {wording} line came to $2.10 this year."))


@pytest.mark.parametrize("text", [
    "Steps of $2.10 were taken.",
    "A dividendless year closed at $2.10.",
    "Its per-share-class fee was $2.10.",
    "The shares rose $2.10.",
])
def test_per_share_wording_counts_only_as_whole_words(text):
    figure = cited(text)

    assert not supports(Figure(2.1, "USD per share"), figure)
    assert supports(Figure(2.1, "USD"), figure)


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


@pytest.mark.parametrize("text", [
    "Diluted EPS was $2.10 and $8.2 billion was returned to shareholders.",
    "Revenue was $2.10 and $8.2 billion.",
    "Revenue was $2.1 – $8.2 billion.",
    "Volumes were 2.10, 2.15 or 8.2 million units.",
])
def test_a_number_joined_to_a_later_number_with_a_scale_is_never_supported(text):
    first, *_ = cited_figures([(1, text)])

    assert (first.kind, first.scale) == ("ambiguous", None)
    assert not supported_by_any(first)
    assert not supports(Figure(2_104_000_000.0, "USD"), first)


def test_amounts_to_the_cent_with_nothing_to_share_are_per_share_figures():
    for figure, value in zip(cited_figures([(1, "EPS rose from $1.90 to $2.10.")]), (1.9, 2.1)):
        assert supports(Figure(value, "USD per share"), figure)


def test_the_second_number_of_a_range_takes_the_currency_sign_of_the_first():
    _, second = cited_figures([(1, "EPS of $2.10–2.30.")])

    assert supports(Figure(2.3, "USD per share"), second)


@pytest.mark.parametrize("header", [
    "| Year | Revenue ($ millions) | Net income |", "| Year | Revenue (millions) | Net income |",
    "| Year | Revenue (bn) | Net income |", "| Year | Gross margin (%) | Net margin |",
    "| Year | Gross margin (percent) | Net margin |", "| Year | Revenue (M) | Net income |",
    "| Year | Revenue (MN) | Net income |", "| Year | Revenue ( Tn ) | Net income |",
    "| Year | Revenue $bn | Net income |", "| Year | Revenue (US$ mn) | Net income |",
    "| Year | Revenue (USD mn) | Net income |", "| Year | Revenue (in mn) | Net income |",
    "| Year | Revenue (USD bn) | Net income |", "| Year | Revenue (US dollars) | Net income |",
    "| Year | Margins (percentages) | Net income |"])
def test_a_bare_number_under_a_header_that_carries_a_unit_is_unmarked(header):
    figures = paragraph(header, "| --- | --- | --- |", "| FY2025 | 99,999 | (12,345.6) |")

    assert [(f.line, f.text, f.number, f.decimals, f.kind) for f in figures] == [
        (3, "99,999", Decimal("99999"), 0, "unmarked"), (3, "(12,345.6)", Decimal("12345.6"), 1, "unmarked")]
    assert not any(supported_by_any(f) for f in figures)


def test_a_bare_number_in_a_row_whose_label_carries_a_unit_is_unmarked():
    figures = paragraph("| Metric | FY2024 | FY2025 |", "| --- | --- | --- |",
                        "| Revenue ($) | 44,100 | -46,400 |", "| Stores | 1,018 | 1,034 |")

    assert [(f.line, f.text, f.kind) for f in figures] == [(3, "44,100", "unmarked"), (3, "-46,400", "unmarked")]


def test_a_bare_number_in_a_table_without_a_unit_is_left_alone():
    figures = paragraph("| Metric | FY2024 | FY2025 |", "| --- | --- | --- |",
                        "| Stores | 1,018 | 1,034 |", "| Employees | 83,700 | 79,400 |")

    assert figures == []


@pytest.mark.parametrize("lines", [
    ("| Store count | TN | MN |", "| --- | --- | --- |", "| FY2025 | 12 | 15 |"),
    ("| State | FY2024 | FY2025 |", "| --- | --- | --- |", "| TN | 12 | 15 |", "| MN | 9 | 11 |"),
    ("| Stores by state | TN, MN and BN | Total |", "| --- | --- | --- |", "| FY2025 | 12 | 15 |"),
])
def test_a_state_code_is_not_a_scale_in_a_heading(lines):
    assert paragraph(*lines) == []


def test_a_year_and_a_cell_with_words_are_not_unmarked():
    figures = paragraph("| ($ millions) | 2024 | 2025 |", "| --- | --- | --- |",
                        "| Founded | 1964 | 2025 |", "| Revenue | about 46 | 46 to 48 |")

    assert figures == []


def test_a_marked_figure_in_a_unit_headed_table_keeps_its_own_kind():
    figures = paragraph("| Year | Revenue ($B) | Margin |", "| --- | --- | --- |",
                        "| FY2025 | $46.4 | 42.9% |")

    assert [(f.text, f.kind) for f in figures] == [("$46.4", "currency"), ("42.9%", "percent")]


def test_the_header_row_itself_is_not_read_for_unmarked_cells():
    assert paragraph("| Revenue ($ millions) | 12 | 15 |", "| --- | --- | --- |") == []


@pytest.mark.parametrize("title", [
    ("**Income statement (millions of US dollars)**", ""),
    ("Revenue by segment (millions of US dollars and percentages)",),
    ("### Per-share figures (US dollars per share)", ""),
])
def test_a_table_whose_title_line_states_a_unit_has_unmarked_bare_cells(title):
    figures = paragraph(*title, "| Line item | FY2024 | FY2025 |", "| :--- | ---: | ---: |",
                        "| Revenue | 44,100 | 2.10 |", "| Gross margin | 40.1% | 42.9% |")

    assert [(f.text, f.kind) for f in figures] == [
        ("44,100", "unmarked"), ("2.10", "unmarked"), ("40.1%", "percent"), ("42.9%", "percent")]


@pytest.mark.parametrize("above", [
    ("**Store count**", ""),
    ("Figures are in millions of US dollars.", "", "Stores grew in every region.", ""),
    ("Figures are in millions of US dollars.", "", ""),
    ("| Note | in millions |", "", ),
    ("Revenue grew to $46.4 billion, while stores grew 2%:",),
])
def test_only_the_line_just_above_a_table_is_its_title(above):
    figures = paragraph(*above, "| Metric | FY2024 | FY2025 |", "| --- | --- | --- |", "| Stores | 1,018 | 1,034 |")

    assert [f for f in figures if f.kind == "unmarked"] == []


@pytest.mark.parametrize("lines", [
    ("| Company | Stores | Employees |", "| --- | --- | --- |",
     "| Dollar General | 20,000 | 170,000 |", "| Dollar Tree | 16,000 | 200,000 |"),
    ("**Stores of discount rivals (Dollar General and Dollar Tree)**", "",
     "| Year | Stores | Employees |", "| --- | --- | --- |", "| FY2025 | 20,000 | 170,000 |"),
    ("| Year | Stores (Dollar General) | Employees |", "| --- | --- | --- |", "| FY2025 | 20,000 | 170,000 |"),
    ("| Year | Dollars spent | Percentages |", "| --- | --- | --- |", "| FY2025 | 20,000 | 170,000 |"),
])
def test_a_company_named_dollar_is_not_a_unit(lines):
    assert paragraph(*lines) == []
