from datetime import date

import pytest

from research_data.aggregate.growth import growth_metrics
from research_data.domain.records import LineItemValue, MetricValue


def _value(line_item, period_type, year, quarter, amount):
    return LineItemValue(line_item, period_type, year, quarter, date(year, 12, 31), amount, "resolved", None, "")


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
