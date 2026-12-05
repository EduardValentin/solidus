import math
from dataclasses import replace
from datetime import date

import pytest

from solidus.kernel.facade import ASSUMPTION_NAMES
from solidus.figures.projections import project, read_assumptions, TOO_LARGE, unshowable_figures
from solidus.kernel.records import ProjectionAssumptions, ProjectionBase, ProjectionYear

STEADY = dict(revenue_growth_pct_year1=10, revenue_growth_pct_year5=10, net_margin_pct_year1=10, net_margin_pct_year5=10,
              fcf_margin_pct_year1=8, fcf_margin_pct_year5=8, share_count_change_pct=0, dividend_per_share_year1=0,
              dividend_growth_pct=0, pe_year5=20)

BASE = ProjectionBase(
    year=ProjectionYear(fiscal_year=2026, revenue=1000.0, diluted_shares=100.0, revenue_growth_pct=None,
                        net_margin_pct=None, net_income=None, fcf_margin_pct=None, fcf=None, eps=None,
                        dividend_per_share=None),
    price=20.0, price_as_of=date(2026, 11, 18))


def _case(**changes: float):
    return project(BASE, ProjectionAssumptions(**{**STEADY, **changes}))


def test_steady_assumptions_compound_revenue_and_profit():
    case = _case()
    first, last = case.years[0], case.years[4]
    assert (first.fiscal_year, first.revenue, first.net_income, first.fcf) == (2027, pytest.approx(1100.0),
                                                                              pytest.approx(110.0), pytest.approx(88.0))
    assert first.eps == pytest.approx(1.10)
    assert (last.fiscal_year, last.revenue) == (2031, pytest.approx(1610.51))
    assert case.share_price_year5 == pytest.approx(32.2102)
    assert case.yearly_return_pct == pytest.approx(10.0, abs=0.01)


def test_growth_and_margins_move_in_equal_yearly_steps():
    case = _case(revenue_growth_pct_year5=2, net_margin_pct_year5=14)
    assert [y.revenue_growth_pct for y in case.years] == pytest.approx([10, 8, 6, 4, 2])
    assert [y.net_margin_pct for y in case.years] == pytest.approx([10, 11, 12, 13, 14])
    assert case.years[1].revenue == pytest.approx(1188.0)


def test_the_share_count_changes_by_the_same_rate_each_year():
    case = _case(share_count_change_pct=-2)
    assert case.years[0].diluted_shares == pytest.approx(98.0)
    assert case.years[1].diluted_shares == pytest.approx(96.04)


def test_dividends_grow_and_count_in_the_return():
    case = _case(dividend_per_share_year1=1.0, dividend_growth_pct=10)
    assert [y.dividend_per_share for y in case.years] == pytest.approx([1.0, 1.1, 1.21, 1.331, 1.4641])
    assert case.dividends_per_share_total == pytest.approx(6.1051)
    assert case.yearly_return_pct == pytest.approx(((32.2102 + 6.1051) / 20) ** 0.2 * 100 - 100, abs=0.001)


@pytest.mark.parametrize("year5_margin", [-5, 0])
def test_a_case_without_year_five_profit_has_no_price_and_no_return(year5_margin):
    case = _case(net_margin_pct_year1=-5 if year5_margin < 0 else 10, net_margin_pct_year5=year5_margin)
    assert (case.share_price_year5, case.yearly_return_pct) == (None, None)
    assert all(y.eps is not None for y in case.years)


def test_ten_sound_numbers_are_read():
    raw = {**STEADY, "pe_year5": 18.5}
    assumptions, reasons = read_assumptions(raw)
    assert reasons == []
    assert assumptions == ProjectionAssumptions(**{name: float(value) for name, value in raw.items()})
    assert all(isinstance(getattr(assumptions, name), float) for name in ASSUMPTION_NAMES)


NAMES = ", ".join(ASSUMPTION_NAMES)


@pytest.mark.parametrize("raw, reason", [
    (None, f"assumptions must be an object with these numbers: {NAMES}"),
    ([1, 2], f"assumptions must be an object with these numbers: {NAMES}"),
    ({k: v for k, v in STEADY.items() if k != "pe_year5"}, "pe_year5 is missing"),
    ({**STEADY, "beta": 1}, "beta is not an assumption"),
    ({**STEADY, "pe_year5": "20"}, "pe_year5 must be a number"),
    ({**STEADY, "pe_year5": True}, "pe_year5 must be a number"),
    ({**STEADY, "pe_year5": float("nan")}, "pe_year5 must be a number"),
    ({**STEADY, "pe_year5": float("inf")}, "pe_year5 must be a number"),
    ({**STEADY, "revenue_growth_pct_year1": -100}, "revenue_growth_pct_year1 must be above -100 and at most 1000"),
    ({**STEADY, "revenue_growth_pct_year5": -150}, "revenue_growth_pct_year5 must be above -100 and at most 1000"),
    ({**STEADY, "share_count_change_pct": -100}, "share_count_change_pct must be above -100 and at most 1000"),
    ({**STEADY, "dividend_growth_pct": -100}, "dividend_growth_pct must be above -100 and at most 1000"),
    ({**STEADY, "net_margin_pct_year1": 101}, "net_margin_pct_year1 must be between -100 and 100"),
    ({**STEADY, "net_margin_pct_year5": -101}, "net_margin_pct_year5 must be between -100 and 100"),
    ({**STEADY, "fcf_margin_pct_year1": 100.5}, "fcf_margin_pct_year1 must be between -100 and 100"),
    ({**STEADY, "fcf_margin_pct_year5": -200}, "fcf_margin_pct_year5 must be between -100 and 100"),
    ({**STEADY, "revenue_growth_pct_year1": 1000.5}, "revenue_growth_pct_year1 must be above -100 and at most 1000"),
    ({**STEADY, "dividend_growth_pct": 1e100}, "dividend_growth_pct must be above -100 and at most 1000"),
    ({**STEADY, "pe_year5": 1001}, "pe_year5 must be above 0 and at most 1000"),
    ({**STEADY, "dividend_per_share_year1": 1000001}, "dividend_per_share_year1 must be between 0 and 1000000"),
    ({**STEADY, "pe_year5": 10**400}, "pe_year5 must be a number"),
    ({**STEADY, "pe_year5": 0}, "pe_year5 must be above 0 and at most 1000"),
    ({**STEADY, "dividend_per_share_year1": -0.5}, "dividend_per_share_year1 must be between 0 and 1000000"),
])
def test_each_unsound_assumption_is_named(raw, reason):
    assumptions, reasons = read_assumptions(raw)
    assert assumptions is None
    assert reasons == [reason]


def test_every_problem_is_named_in_one_answer():
    raw = {k: v for k, v in STEADY.items() if k != "dividend_growth_pct"}
    raw.update(pe_year5=0, beta=1)
    assert read_assumptions(raw) == (None, ["dividend_growth_pct is missing", "beta is not an assumption",
                                            "pe_year5 must be above 0 and at most 1000"])


def _shown(case) -> list:
    return unshowable_figures(case)


def test_shares_that_collapse_give_figures_too_large_to_show():
    base = ProjectionBase(year=replace(BASE.year, revenue=1e12, diluted_shares=100e6), price=20.0,
                          price_as_of=date(2026, 11, 18))
    case = project(base, ProjectionAssumptions(**{**STEADY, "revenue_growth_pct_year1": 1000,
                                                  "revenue_growth_pct_year5": 1000, "share_count_change_pct": -99.9}))

    assert _shown(case) == [TOO_LARGE]


def test_a_case_that_stays_under_the_limit_has_nothing_to_refuse():
    assert _shown(_case()) == []


@pytest.mark.parametrize("field, value", [("share_price_year5", 1e15), ("yearly_return_pct", float("inf")),
                                          ("dividends_per_share_total", -1e15)])
def test_each_result_is_checked_against_the_limit(field, value):
    assert _shown(replace(_case(), **{field: value})) == [TOO_LARGE]


def test_a_value_inside_a_projected_year_is_checked():
    case = _case()
    huge = replace(case, years=(*case.years[:4], replace(case.years[4], fcf=1e15)))

    assert _shown(huge) == [TOO_LARGE]


def test_free_cash_flow_margin_moves_in_equal_yearly_steps():
    case = _case(fcf_margin_pct_year1=8, fcf_margin_pct_year5=12, revenue_growth_pct_year1=0,
                 revenue_growth_pct_year5=0)
    assert [y.fcf_margin_pct for y in case.years] == pytest.approx([8, 9, 10, 11, 12])
    assert [y.fcf for y in case.years] == pytest.approx([80, 90, 100, 110, 120])
