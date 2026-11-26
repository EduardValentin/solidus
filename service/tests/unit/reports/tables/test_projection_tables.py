from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from research_data.aggregate.projections import project, unshowable_figures
from research_data.domain.records import ProjectionAssumptions, ProjectionBase, ProjectionCase, ProjectionYear
from research_data.reports.tables.model import render
from research_data.reports.tables.projections import projection_assumptions, projection_case, projection_summary

MILLION = 1_000_000.0
STEADY = dict(revenue_growth_pct_year1=10, revenue_growth_pct_year5=10, net_margin_pct_year1=10, net_margin_pct_year5=10,
              fcf_margin_pct_year1=8, fcf_margin_pct_year5=8, share_count_change_pct=0, dividend_per_share_year1=0,
              dividend_growth_pct=0, pe_year5=20)
BASE_YEAR = ProjectionYear(fiscal_year=2026, revenue=1000 * MILLION, diluted_shares=100 * MILLION,
                           revenue_growth_pct=None, net_margin_pct=None, net_income=None, fcf_margin_pct=None,
                           fcf=None, eps=None, dividend_per_share=None)
PRICE_DAY = date(2026, 11, 18)
COMPUTED = datetime(2026, 11, 20, 9, 30, tzinfo=UTC)


def case(name, *, stage="proposed", price_day=PRICE_DAY, computed=COMPUTED, **changes):
    assumptions = ProjectionAssumptions(**{**STEADY, **changes})
    base = ProjectionBase(BASE_YEAR, 20.0, price_day)
    result = project(base, assumptions)
    return ProjectionCase(name, stage, assumptions, base, result.years, result.dividends_per_share_total,
                          result.share_price_year5, result.yearly_return_pct, computed)


def three(**stage):
    return [case("bull", net_margin_pct_year5=12, **stage), case("base", **stage),
            case("bear", net_margin_pct_year5=8, revenue_growth_pct_year5=4, **stage)]


def test_the_assumptions_table_shows_ten_rows_for_three_cases():
    assert render(projection_assumptions(three(), "MINI")) == """\
**Projection assumptions (percentages, US dollars per share and a multiple)**

|  | Bull | Base | Bear |
| :--- | ---: | ---: | ---: |
| Revenue growth in year one | 10.0% | 10.0% | 10.0% |
| Revenue growth in year five | 10.0% | 10.0% | 4.0% |
| Net margin in year one (net income as a share of revenue) | 10.0% | 10.0% | 10.0% |
| Net margin in year five | 12.0% | 10.0% | 8.0% |
| Free cash flow margin in year one (free cash flow as a share of revenue) | 8.0% | 8.0% | 8.0% |
| Free cash flow margin in year five | 8.0% | 8.0% | 8.0% |
| Yearly change in the diluted share count | 0.0% | 0.0% | 0.0% |
| Dividend per share in year one | 0.00 | 0.00 | 0.00 |
| Yearly growth of the dividend per share | 0.0% | 0.0% | 0.0% |
| Price-to-earnings multiple in year five | 20.00 | 20.00 | 20.00 |

Between year one and year five, revenue growth and the two margins move in equal yearly steps.

These assumptions are proposals; the owner has not settled them.
"""


def test_the_assumptions_note_says_proposed_until_all_three_are_settled():
    settled = three(stage="settled")
    later = replace(settled[1], computed_at=datetime(2026, 11, 22, 8, 0, tzinfo=UTC))

    assert projection_assumptions([settled[0], later, settled[2]], "MINI").notes[1] == (
        "The owner settled these assumptions on 22 Nov 2026.")
    assert projection_assumptions([settled[0], replace(settled[1], stage="proposed"), settled[2]], "MINI").notes[1] == (
        "These assumptions are proposals; the owner has not settled them.")


def test_a_case_table_sets_the_reported_year_beside_five_projected_years():
    table = projection_case(three(), "base", "MINI")

    assert table.title == ("Base case, five years from FY2026 (millions of US dollars, except percentages, "
                           "share counts and per-share amounts)")
    assert table.columns == ("", "FY2026 (reported)", "FY2027", "FY2028", "FY2029", "FY2030", "FY2031")
    assert render(table).splitlines()[4:] == [
        "| Revenue | 1,000 | 1,100 | 1,210 | 1,331 | 1,464 | 1,611 |",
        "| Revenue growth against the prior year | — | 10.0% | 10.0% | 10.0% | 10.0% | 10.0% |",
        "| Net margin (net income as a share of revenue) | — | 10.0% | 10.0% | 10.0% | 10.0% | 10.0% |",
        "| Net income | — | 110 | 121 | 133 | 146 | 161 |",
        "| Free cash flow margin (free cash flow as a share of revenue) | — | 8.0% | 8.0% | 8.0% | 8.0% | 8.0% |",
        "| Free cash flow | — | 88 | 97 | 106 | 117 | 129 |",
        "| Diluted shares | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |",
        "| Earnings per diluted share | — | 1.10 | 1.21 | 1.33 | 1.46 | 1.61 |",
        "| Dividend per share | — | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |",
    ]
    assert table.notes == ()


def test_the_summary_states_price_dividends_and_return_for_each_case():
    assert render(projection_summary(three(), "MINI")) == """\
**What each case returns (US dollars per share, percentages and a multiple)**

|  | Bull | Base | Bear |
| :--- | ---: | ---: | ---: |
| Earnings per diluted share in year five | 1.93 | 1.61 | 1.12 |
| Price-to-earnings multiple in year five | 20.00 | 20.00 | 20.00 |
| Share price in year five (earnings per share times the multiple) | 38.65 | 32.21 | 22.42 |
| Dividends per share over the five years | 0.00 | 0.00 | 0.00 |
| Closing share price used | 20.00 | 20.00 | 20.00 |
| Yearly return over the five years, dividends included | 14.1% | 10.0% | 2.3% |

The closing share price is that of 18 Nov 2026.
"""


def test_a_case_that_ends_in_a_loss_reads_as_a_dash_with_a_note():
    losing = case("bear", net_margin_pct_year1=-5, net_margin_pct_year5=-5)
    cases = [three()[0], three()[1], losing]
    loss = "The bear case ends year five with a loss, so it has no share price and no yearly return."

    summary = projection_summary(cases, "MINI")

    assert [row[3].text for row in summary.rows[2:]] == ["—", "0.00", "20.00", "—"]
    assert loss in summary.notes
    assert projection_case(cases, "bear", "MINI").notes == (loss,)
    assert projection_case(cases, "base", "MINI").notes == ()


def test_the_summary_says_when_the_cases_are_out_of_order():
    bull, base, bear = three()
    swapped = [replace(bull, share_price_year5=30.0), replace(base, share_price_year5=35.0),
               replace(bear, share_price_year5=36.0)]

    notes = projection_summary(swapped, "MINI").notes

    assert notes[-2:] == ("The bear case ends year five above the base case.",
                          "The base case ends year five above the bull case.")
    assert projection_summary(three(), "MINI").notes == ("The closing share price is that of 18 Nov 2026.",)


def test_an_empty_price_is_never_compared():
    bull, base, bear = three()
    notes = projection_summary([bull, replace(base, share_price_year5=None), bear], "MINI").notes

    assert all("above" not in note for note in notes)


def test_cases_priced_on_different_days_each_name_their_day():
    bull, base, bear = three()
    later = replace(bear, base=replace(bear.base, price_as_of=date(2026, 11, 20)))

    assert projection_summary([bull, base, later], "MINI").notes == (
        "The closing share price of the bull case is that of 18 Nov 2026.",
        "The closing share price of the base case is that of 18 Nov 2026.",
        "The closing share price of the bear case is that of 20 Nov 2026.")


def test_a_missing_case_is_named():
    bull, base, _ = three()

    with pytest.raises(ValueError, match="^the bear case is not stored$"):
        projection_assumptions([bull, base], "MINI")
    with pytest.raises(ValueError, match="^the bull case is not stored$"):
        projection_summary([base], "MINI")
    with pytest.raises(ValueError, match="^the bear case is not stored$"):
        projection_case([bull, base], "bear", "MINI")


def test_no_stored_case_is_refused_by_all_three_tables():
    message = "^no projections are stored for MINI; compute them with compute_projections$"
    with pytest.raises(ValueError, match=message):
        projection_assumptions([], "MINI")
    with pytest.raises(ValueError, match=message):
        projection_case([], "base", "MINI")
    with pytest.raises(ValueError, match=message):
        projection_summary([], "MINI")


def test_a_case_that_is_not_one_of_the_three_is_refused():
    with pytest.raises(ValueError, match="^projection_case needs a case: bull, base or bear$"):
        projection_case(three(), "middle", "MINI")


def _starting_from(case, fiscal_year):
    return replace(case, base=replace(case.base, year=replace(case.base.year, fiscal_year=fiscal_year)))


def test_cases_with_different_base_years_each_name_theirs():
    bull, base, bear = three()
    mixed = [bull, base, _starting_from(bear, 2025)]
    notes = (
        "The bull case starts from FY2026.", "The base case starts from FY2026.",
        "The bear case starts from FY2025.")

    assert projection_summary(mixed, "MINI").notes == (
        *notes, "The closing share price is that of 18 Nov 2026.")
    assert projection_assumptions(mixed, "MINI").notes == (
        "Between year one and year five, revenue growth and the two margins move in equal yearly steps.",
        *notes, "These assumptions are proposals; the owner has not settled them.")


def test_cases_with_one_base_year_name_none():
    assert not any("starts from" in note for note in projection_summary(three(), "MINI").notes)
    assert not any("starts from" in note for note in projection_assumptions(three(), "MINI").notes)


def test_cases_at_the_bounds_that_stay_under_the_limit_render_in_all_three_tables():
    base = ProjectionBase(replace(BASE_YEAR, revenue=1e9, diluted_shares=100.0), 0.01, PRICE_DAY)
    assumptions = ProjectionAssumptions(
        revenue_growth_pct_year1=1000, revenue_growth_pct_year5=1000, net_margin_pct_year1=100,
        net_margin_pct_year5=100, fcf_margin_pct_year1=100, fcf_margin_pct_year5=100, share_count_change_pct=1000,
        dividend_per_share_year1=1000000, dividend_growth_pct=1000, pe_year5=1000)
    result = project(base, assumptions)
    assert unshowable_figures(result) == []
    stored = [ProjectionCase(name, "proposed", assumptions, base, result.years, result.dividends_per_share_total,
                             result.share_price_year5, result.yearly_return_pct, COMPUTED)
              for name in ("bull", "base", "bear")]

    rendered = [render(projection_assumptions(stored, "MINI")), render(projection_summary(stored, "MINI")),
                *(render(projection_case(stored, name, "MINI")) for name in ("bull", "base", "bear"))]

    assert all(rendered)
