from datetime import date

import pytest

from solidus.figures.growth import growth_metrics
from solidus.kernel.records import LineItemValue, MetricValue


def _value(line_item, period_type, year, quarter, amount):
    end = date(year, 12, 31) if quarter is None else date(year, 3 * quarter, 30)
    return LineItemValue(line_item, period_type, year, quarter, end, amount, "resolved", None, "")


def _yearly(line_item, figures, first_year=2024):
    return [_value(line_item, "FY", first_year + i, None, amount) for i, amount in enumerate(figures)]


def _row(rows, metric, period_type="FY", year=2025, quarter=None):
    [row] = [r for r in rows if (r.metric, r.period_type, r.fiscal_year, r.fiscal_quarter) ==
             (metric, period_type, year, quarter)]
    return row


def test_growth_against_the_prior_year():
    rows = growth_metrics(_yearly("revenue", [100.0, 110.0]), [])
    assert _row(rows, "revenue_growth_pct").value == pytest.approx(10.0)
    assert _row(rows, "revenue_growth_pct", year=2024).value is None
    assert _row(rows, "revenue_growth_pct").inputs == ("revenue",)


@pytest.mark.parametrize("earlier", [-5.0, 0.0])
def test_growth_is_empty_when_the_earlier_figure_is_not_above_zero(earlier):
    rows = growth_metrics(_yearly("net_income", [earlier, 10.0]), [])
    assert _row(rows, "net_income_growth_pct").value is None


def test_growth_is_empty_when_either_end_is_missing():
    values = [*_yearly("revenue", [100.0, None, 120.0])]
    rows = growth_metrics(values, [])
    assert _row(rows, "revenue_growth_pct", year=2025).value is None
    assert _row(rows, "revenue_growth_pct", year=2026).value is None


def test_a_quarter_is_compared_with_the_same_quarter_a_year_earlier():
    values = [_value("revenue", "Q", 2025, 2, 80.0), _value("revenue", "Q", 2026, 2, 100.0),
              _value("revenue", "Q", 2026, 1, 50.0)]
    rows = growth_metrics(values, [])
    assert _row(rows, "revenue_growth_pct", "Q", 2026, 2).value == pytest.approx(25.0)
    assert _row(rows, "revenue_growth_pct", "Q", 2026, 1).value is None


def test_trailing_twelve_months_are_compared_with_the_twelve_months_before():
    quarters = [_value("revenue", "Q", 2025, q, 10.0) for q in (1, 2, 3, 4)]
    quarters += [_value("revenue", "Q", 2026, q, 12.0) for q in (1, 2, 3, 4)]
    values = [*quarters, _value("revenue", "TTM", 2026, 4, 48.0)]
    rows = growth_metrics(values, [])
    assert _row(rows, "revenue_growth_pct", "TTM", 2026, 4).value == pytest.approx(20.0)


def test_compound_growth_over_three_and_five_years():
    rows = growth_metrics(_yearly("revenue", [100.0, 110.0, 121.0, 133.1, 146.41, 161.051]), [])
    assert _row(rows, "revenue_growth_3y_pct", year=2027).value == pytest.approx(10.0)
    assert _row(rows, "revenue_growth_5y_pct", year=2029).value == pytest.approx(10.0)
    assert _row(rows, "revenue_growth_3y_pct", year=2025).value is None


def test_compound_growth_is_empty_when_the_later_figure_is_not_above_zero():
    rows = growth_metrics(_yearly("net_income", [100.0, 90.0, 80.0, -10.0]), [])
    assert _row(rows, "net_income_growth_3y_pct", year=2027).value is None


def test_window_growth_is_stored_on_the_latest_fiscal_year_only():
    figures = [100.0 * 1.1 ** i for i in range(10)]
    rows = growth_metrics(_yearly("revenue", figures), [])
    assert _row(rows, "revenue_growth_window_pct", year=2033).value == pytest.approx(10.0)
    assert [r.fiscal_year for r in rows if r.metric == "revenue_growth_window_pct"] == [2033]


def test_eps_and_fcf_growth_are_read_from_the_metrics():
    metrics = [MetricValue(name, "FY", year, None, amount, ())
               for name, (first, second) in {"eps": (2.0, 3.0), "fcf": (50.0, 40.0)}.items()
               for year, amount in ((2024, first), (2025, second))]
    rows = growth_metrics([_value("revenue", "FY", 2024, None, 1.0)], metrics)
    assert _row(rows, "eps_growth_pct").value == pytest.approx(50.0)
    assert _row(rows, "fcf_growth_pct").value == pytest.approx(-20.0)
    assert _row(rows, "eps_growth_pct").inputs == ("eps",)


def _ending(period_type, year, quarter, end, amount):
    return LineItemValue("revenue", period_type, year, quarter, end, amount, "resolved", None, "")


def december_years_then_march_years():
    return [*(_ending("FY", year, None, date(year, 12, 31), 100.0 + year - 2019) for year in (2019, 2020, 2021)),
            *(_ending("FY", year, None, date(year, 3, 31), 200.0 + year - 2023) for year in (2023, 2024, 2025, 2026))]


def test_annual_growth_never_crosses_a_move_of_the_year_end():
    rows = growth_metrics(december_years_then_march_years(), [])
    assert _row(rows, "revenue_growth_pct", year=2021).value == pytest.approx(100 / 101)
    assert _row(rows, "revenue_growth_pct", year=2023).value is None
    assert _row(rows, "revenue_growth_pct", year=2024).value == pytest.approx(0.5)
    assert _row(rows, "revenue_growth_3y_pct", year=2024).value is None
    assert _row(rows, "revenue_growth_3y_pct", year=2026).value is not None
    assert _row(rows, "revenue_growth_window_pct", year=2026).value is None


def test_annual_growth_is_empty_when_names_follow_on_but_the_years_do_not():
    values = [_ending("FY", 2019, None, date(2019, 6, 28), 100.0), _ending("FY", 2020, None, date(2021, 1, 1), 120.0)]
    assert _row(growth_metrics(values, []), "revenue_growth_pct", year=2020).value is None


def test_a_quarter_after_the_move_is_compared_with_the_one_that_ended_a_year_earlier():
    values = [_ending("Q", 2021, 2, date(2021, 6, 30), 80.0), _ending("Q", 2023, 1, date(2022, 6, 30), 100.0)]
    assert _row(growth_metrics(values, []), "revenue_growth_pct", "Q", 2023, 1).value == pytest.approx(25.0)


def test_trailing_growth_is_empty_when_the_twelve_months_before_hold_the_transition():
    quarters = [(2021, 3, date(2021, 9, 30)), (2021, 4, date(2021, 12, 31)), (2023, 1, date(2022, 6, 30))]
    values = [*(_ending("Q", 2021, number, end, 10.0) for number, end in ((1, date(2021, 3, 31)), (2, date(2021, 6, 30)))),
              *(_ending("Q", year, number, end, 10.0) for year, number, end in quarters),
              _ending("TTM", 2024, 1, date(2023, 6, 30), 48.0)]
    assert _row(growth_metrics(values, []), "revenue_growth_pct", "TTM", 2024, 1).value is None
