from datetime import date

import pytest

from solidus.reports.tables.breakdown import revenue_breakdown
from solidus.kernel.facade import YearEndChange
from solidus.kernel.records import BreakdownFigure

MILLION = 1_000_000.0
YEAR_END = {2025: date(2025, 5, 31), 2026: date(2026, 5, 31)}


def figure(member, position, year, value, share, growth, breakdown="regions"):
    return BreakdownFigure(breakdown, member, position, year, YEAR_END[year], value, share, growth)


def texts(table):
    return [[cell.text for cell in row] for row in table.rows]


def test_each_member_has_an_amount_a_share_and_a_growth_row():
    figures = [
        figure("Europe", 2, 2026, 13_000 * MILLION, 28.0, 4.0),
        figure("North America", 1, 2026, 19_000 * MILLION, 41.0, 3.25),
        figure("North America", 1, 2025, 18_400 * MILLION, 40.0, None),
        figure("Footwear", 1, 2026, 30_000 * MILLION, 65.0, 1.0, breakdown="products"),
    ]
    table = revenue_breakdown("regions", figures, {"regions", "products"})

    assert table.name == "revenue_by_region"
    assert table.title == "Revenue by region (millions of US dollars and percentages)"
    assert table.columns == ("", "FY2025", "FY2026")
    assert texts(table) == [
        ["North America", "18,400", "19,000"],
        ["North America, share of total revenue", "40.0%", "41.0%"],
        ["North America, growth against the prior year", "—", "3.3%"],
        ["Europe", "—", "13,000"],
        ["Europe, share of total revenue", "—", "28.0%"],
        ["Europe, growth against the prior year", "—", "4.0%"],
    ]


def test_growth_is_shown_only_when_both_years_are_above_zero():
    figures = [
        figure("Corporate", 1, 2025, 27 * MILLION, 0.1, None),
        figure("Corporate", 1, 2026, -42 * MILLION, -0.1, -255.6),
        figure("Europe", 2, 2025, -5 * MILLION, -0.1, None),
        figure("Europe", 2, 2026, 13 * MILLION, 0.1, 360.0),
        figure("Asia", 3, 2025, 10 * MILLION, 0.1, None),
        figure("Asia", 3, 2026, 12 * MILLION, 0.1, 20.0),
    ]
    growth = [row for row in texts(revenue_breakdown("regions", figures, {"regions"})) if "growth" in row[0]]

    assert growth == [
        ["Corporate, growth against the prior year", "—", "—"],
        ["Europe, growth against the prior year", "—", "—"],
        ["Asia, growth against the prior year", "—", "20.0%"],
    ]


def test_a_breakdown_that_is_not_stored_is_refused():
    with pytest.raises(ValueError, match="^no breakdown named segments is stored$"):
        revenue_breakdown("segments", [figure("Footwear", 1, 2026, MILLION, 100.0, None, breakdown="products")],
                          {"products"})


def test_a_stored_breakdown_with_no_year_that_adds_up_points_at_the_checks():
    with pytest.raises(ValueError, match=(
            "^the segments breakdown is stored but does not add up in any year; read the checks table$")):
        revenue_breakdown("segments", [figure("Europe", 1, 2026, 1.0, 1.0, None)], {"segments", "regions"})


def test_a_breakdown_that_was_never_proposed_is_named_as_not_stored():
    with pytest.raises(ValueError, match="^no breakdown named segments is stored$"):
        revenue_breakdown("segments", [], {"regions"})


def test_a_change_of_year_end_within_the_years_shown_is_named():
    change = YearEndChange(2025, date(2025, 5, 31), 2026, date(2026, 1, 1), date(2026, 12, 31))
    figures = [figure("Europe", 1, year, MILLION, 100.0, None) for year in (2025, 2026)]

    assert revenue_breakdown("regions", figures, {"regions"}, [change]).notes == (change.sentence,)
    assert revenue_breakdown("regions", figures[1:], {"regions"}, [change]).notes == ()
