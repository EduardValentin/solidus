from datetime import date

import pytest

from solidus.figures.metrics import compute_metrics, trend
from solidus.kernel.records import LineItemValue, MetricValue

FISCAL_YEAR = 2024
YEAR_END = date(2024, 12, 31)
M = 1_000_000

ANNUAL_METRICS = {
    "asset_turnover", "balance_sheet_gap", "book_value_per_diluted_share", "cfo_to_net_income",
    "deferred_revenue_days", "dpo_days", "dso_days", "ebitda", "ebitda_margin_pct",
    "effective_tax_rate_pct", "eps", "fcf", "fcf_conversion_pct", "fcf_margin_pct", "fcf_per_share",
    "gross_margin_pct", "ebitda_to_interest", "invested_capital", "net_debt", "net_debt_to_ebitda",
    "net_margin_pct", "nopat", "operating_margin_pct", "roe_pct", "roic_pct", "sbc_pct_of_revenue",
    "total_debt",
}
INTERIM_METRICS = {
    "eps", "fcf", "fcf_margin_pct", "gross_margin_pct", "net_debt", "net_margin_pct", "operating_margin_pct",
}

APPLE_2024 = {
    "revenue": 391_035 * M,
    "cost_of_revenue": 210_352 * M,
    "gross_profit": 180_683 * M,
    "operating_income": 123_216 * M,
    "depreciation_amortization": 11_445 * M,
    "interest_expense": 3_933 * M,
    "pretax_income": 123_485 * M,
    "income_tax_expense": 29_749 * M,
    "net_income": 93_736 * M,
    "cfo": 118_254 * M,
    "capex": 9_447 * M,
    "sbc": 11_688 * M,
    "cash": 29_943 * M,
    "short_term_investments": 35_228 * M,
    "long_term_debt": 85_750 * M,
    "current_debt": 10_912 * M,
    "book_equity": 56_950 * M,
    "total_assets": 364_980 * M,
    "total_liabilities": 308_030 * M,
    "receivables": 33_410 * M,
    "accounts_payable": 68_960 * M,
    "deferred_revenue": 8_249 * M,
    "diluted_shares": 15_408_095_000,
}


def line_item_value(line_item: str, value: float | None, *, period_type: str = "FY",
                    fiscal_year: int = FISCAL_YEAR, fiscal_quarter: int | None = None,
                    status: str | None = None) -> LineItemValue:
    status = status or ("resolved" if value is not None else "unmapped")
    return LineItemValue(line_item, period_type, fiscal_year, fiscal_quarter, YEAR_END, value, status,
                         None if value is None else f"us-gaap:{line_item}", "")


def annual_values(**line_items: float | None) -> list[LineItemValue]:
    return [line_item_value(name, value) for name, value in line_items.items()]


def metric(metrics: list[MetricValue], name: str, *, period_type: str = "FY",
           fiscal_year: int = FISCAL_YEAR, fiscal_quarter: int | None = None) -> MetricValue:
    [found] = [m for m in metrics
               if (m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter)
               == (name, period_type, fiscal_year, fiscal_quarter)]
    return found


def test_a_metric_is_none_when_any_input_is_none():
    values = annual_values(revenue=1000.0, operating_income=None)
    assert metric(compute_metrics(values), "operating_margin_pct").value is None


def test_net_debt_subtracts_cash_and_short_term_investments():
    values = annual_values(long_term_debt=5_942e6, current_debt=2_000e6, cash=7_563e6, short_term_investments=1_464e6)
    assert metric(compute_metrics(values), "net_debt").value == -1_085e6


@pytest.mark.parametrize("operating_income", [-100.0, -40.0])
@pytest.mark.parametrize("name", ["net_debt_to_ebitda", "ebitda_to_interest"])
def test_a_ratio_on_ebitda_has_no_value_when_ebitda_is_zero_or_negative(name, operating_income):
    values = annual_values(operating_income=operating_income, depreciation_amortization=40.0, interest_expense=10.0,
                           long_term_debt=500.0, current_debt=0.0, cash=100.0, short_term_investments=0.0)
    assert metric(compute_metrics(values), name).value is None


def test_a_ratio_on_ebitda_keeps_its_value_when_ebitda_is_positive():
    values = annual_values(operating_income=60.0, depreciation_amortization=40.0, interest_expense=10.0,
                           long_term_debt=500.0, current_debt=0.0, cash=100.0, short_term_investments=0.0)
    metrics = compute_metrics(values)
    assert metric(metrics, "net_debt_to_ebitda").value == pytest.approx(4.0)
    assert metric(metrics, "ebitda_to_interest").value == pytest.approx(10.0)


def test_return_on_invested_capital_uses_operating_profit_after_tax():
    values = annual_values(operating_income=200.0, pretax_income=200.0, income_tax_expense=50.0,
                           long_term_debt=300.0, current_debt=0.0, book_equity=700.0, cash=100.0, short_term_investments=0.0)
    assert metric(compute_metrics(values), "roic_pct").value == pytest.approx(150.0 / 900.0 * 100)


def test_every_annual_metric_is_produced_for_a_fiscal_year():
    names = {m.metric for m in compute_metrics(annual_values(**APPLE_2024))}
    assert names == ANNUAL_METRICS


def test_annual_margins_and_free_cash_flow():
    metrics = compute_metrics(annual_values(**APPLE_2024))

    assert round(metric(metrics, "gross_margin_pct").value, 1) == 46.2
    assert round(metric(metrics, "net_margin_pct").value, 1) == 24.0
    assert metric(metrics, "fcf").value == (118_254 - 9_447) * M
    assert metric(metrics, "fcf").inputs == ("cfo", "capex")
    assert metric(metrics, "sbc_pct_of_revenue").value == pytest.approx(11_688 / 391_035 * 100)


def test_derived_metrics_are_computed_on_the_line_items():
    metrics = compute_metrics(annual_values(**APPLE_2024))
    ebitda = (123_216 + 11_445) * M
    net_debt = (85_750 + 10_912 - 29_943 - 35_228) * M
    invested_capital = (85_750 + 10_912 + 56_950 - 29_943 - 35_228) * M
    tax_rate = 29_749 / 123_485

    assert metric(metrics, "ebitda").value == ebitda
    assert metric(metrics, "ebitda_margin_pct").value == pytest.approx(ebitda / (391_035 * M) * 100)
    assert metric(metrics, "total_debt").value == (85_750 + 10_912) * M
    assert metric(metrics, "net_debt").value == net_debt
    assert metric(metrics, "net_debt_to_ebitda").value == pytest.approx(net_debt / ebitda)
    assert metric(metrics, "effective_tax_rate_pct").value == pytest.approx(tax_rate * 100)
    assert metric(metrics, "nopat").value == pytest.approx(123_216 * M * (1 - tax_rate))
    assert metric(metrics, "invested_capital").value == invested_capital
    assert metric(metrics, "roic_pct").value == pytest.approx(123_216 * M * (1 - tax_rate) / invested_capital * 100)
    assert metric(metrics, "roe_pct").value == pytest.approx(93_736 / 56_950 * 100)
    assert metric(metrics, "eps").value == pytest.approx(93_736 * M / 15_408_095_000)
    assert metric(metrics, "fcf_per_share").value == pytest.approx((118_254 - 9_447) * M / 15_408_095_000)
    assert metric(metrics, "book_value_per_diluted_share").value == pytest.approx(56_950 * M / 15_408_095_000)
    assert metric(metrics, "ebitda_to_interest").value == pytest.approx(ebitda / (3_933 * M))
    assert metric(metrics, "fcf_conversion_pct").value == pytest.approx((118_254 - 9_447) / 93_736 * 100)
    assert metric(metrics, "cfo_to_net_income").value == pytest.approx(118_254 / 93_736)
    assert metric(metrics, "dso_days").value == pytest.approx(33_410 / 391_035 * 365)
    assert metric(metrics, "dpo_days").value == pytest.approx(68_960 / 210_352 * 365)
    assert metric(metrics, "deferred_revenue_days").value == pytest.approx(8_249 / 391_035 * 365)
    assert metric(metrics, "asset_turnover").value == pytest.approx(391_035 / 364_980)
    assert metric(metrics, "balance_sheet_gap").value == 0


def test_roic_names_every_line_item_it_was_computed_from():
    roic = metric(compute_metrics(annual_values(**APPLE_2024)), "roic_pct")
    assert set(roic.inputs) == {"operating_income", "income_tax_expense", "pretax_income", "long_term_debt",
                                "current_debt", "book_equity", "cash", "short_term_investments"}


def test_net_debt_is_none_without_long_term_debt():
    values = annual_values(revenue=5e9, net_income=5e8, cash=3_726e6, short_term_investments=0.0,
                           current_debt=0.0)
    assert metric(compute_metrics(values), "net_debt").value is None


def test_net_debt_is_none_without_current_debt_rather_than_long_term_debt_alone():
    values = annual_values(cash=100.0, short_term_investments=40.0, long_term_debt=300.0, book_equity=500.0,
                           operating_income=200.0)
    metrics = compute_metrics(values)

    assert metric(metrics, "total_debt").value is None
    assert metric(metrics, "net_debt").value is None
    assert metric(metrics, "invested_capital").value is None


def test_short_term_investments_never_counted_as_zero():
    values = annual_values(cash=100.0, long_term_debt=300.0, current_debt=50.0, book_equity=500.0,
                           short_term_investments=None)
    metrics = compute_metrics(values)

    assert metric(metrics, "total_debt").value == 350.0
    assert metric(metrics, "net_debt").value is None
    assert metric(metrics, "invested_capital").value is None


def test_current_portion_of_debt_is_not_double_counted():
    values = annual_values(long_term_debt=300.0, current_debt=50.0, cash=100.0)
    assert metric(compute_metrics(values), "total_debt").value == 350.0


def test_operating_income_is_never_replaced_by_pretax_income():
    values = annual_values(revenue=1000.0, operating_income=None, pretax_income=200.0, income_tax_expense=50.0,
                           depreciation_amortization=30.0, interest_expense=10.0, long_term_debt=300.0,
                           current_debt=0.0, book_equity=700.0, cash=100.0, short_term_investments=0.0)
    metrics = compute_metrics(values)

    for name in ("operating_margin_pct", "ebitda", "ebitda_margin_pct", "nopat", "roic_pct", "ebitda_to_interest"):
        assert metric(metrics, name).value is None
    assert metric(metrics, "effective_tax_rate_pct").value == pytest.approx(25.0)


def test_a_metric_stays_none_when_an_input_is_unmapped():
    values = [line_item_value("cfo", 500.0), line_item_value("capex", None, status="unmapped")]
    assert metric(compute_metrics(values), "fcf").value is None


def test_a_metric_stays_none_when_an_input_is_a_mismatch():
    values = [line_item_value("revenue", 1000.0), line_item_value("net_income", None, status="mismatch")]
    assert metric(compute_metrics(values), "net_margin_pct").value is None


def test_a_zero_denominator_gives_none():
    values = annual_values(revenue=0.0, net_income=10.0)
    assert metric(compute_metrics(values), "net_margin_pct").value is None


def test_ebitda_is_none_without_depreciation():
    metrics = compute_metrics(annual_values(revenue=1000.0, operating_income=200.0, net_income=150.0,
                                            interest_expense=10.0))
    for name in ("ebitda", "ebitda_margin_pct", "net_debt_to_ebitda", "ebitda_to_interest"):
        assert metric(metrics, name).value is None


def test_roic_is_none_without_book_equity():
    metrics = compute_metrics(annual_values(revenue=1000.0, operating_income=200.0, net_income=150.0,
                                            income_tax_expense=50.0, pretax_income=200.0, cash=100.0,
                                            long_term_debt=300.0, current_debt=50.0, short_term_investments=0.0,
                                            diluted_shares=10.0))

    assert metric(metrics, "nopat").value == pytest.approx(200.0 * (1 - 50.0 / 200.0))
    for name in ("invested_capital", "roic_pct", "roe_pct", "book_value_per_diluted_share"):
        assert metric(metrics, name).value is None


def test_balance_sheet_gap_when_the_sheet_does_not_foot():
    values = annual_values(total_assets=1000.0, total_liabilities=700.0, book_equity=250.0)
    assert metric(compute_metrics(values), "balance_sheet_gap").value == 50.0


def test_extreme_effective_tax_rate_is_not_clamped():
    metrics = compute_metrics(annual_values(operating_income=200.0, pretax_income=100.0, income_tax_expense=-30.0))

    assert metric(metrics, "effective_tax_rate_pct").value == pytest.approx(-30.0)
    assert metric(metrics, "nopat").value == pytest.approx(200.0 * 1.30)


def test_tax_rate_and_nopat_are_none_without_pretax_income():
    metrics = compute_metrics(annual_values(revenue=1000.0, operating_income=200.0, income_tax_expense=50.0,
                                            long_term_debt=1.0, current_debt=1.0, book_equity=1.0, cash=1.0,
                                            short_term_investments=1.0))
    for name in ("effective_tax_rate_pct", "nopat", "roic_pct"):
        assert metric(metrics, name).value is None


def test_dpo_days_is_none_without_cost_of_revenue_while_gross_margin_uses_gross_profit():
    metrics = compute_metrics(annual_values(revenue=1000.0, gross_profit=400.0, accounts_payable=80.0))

    assert metric(metrics, "dpo_days").value is None
    assert metric(metrics, "gross_margin_pct").value == 40.0


def test_gross_margin_falls_back_to_revenue_less_cost_of_revenue():
    gross_margin = metric(compute_metrics(annual_values(revenue=1000.0, cost_of_revenue=650.0, gross_profit=None)),
                          "gross_margin_pct")

    assert gross_margin.value == 35.0
    assert gross_margin.inputs == ("revenue", "cost_of_revenue")


def test_metrics_for_a_quarter():
    values = [line_item_value(name, value, period_type="Q", fiscal_quarter=3) for name, value in {
        "revenue": 100.0, "gross_profit": 40.0, "operating_income": 20.0, "net_income": 15.0,
        "cfo": 30.0, "capex": 5.0, "long_term_debt": 80.0, "current_debt": 10.0, "cash": 50.0,
        "short_term_investments": 5.0, "diluted_shares": 10.0,
    }.items()]
    metrics = compute_metrics(values)

    assert {m.metric for m in metrics} == INTERIM_METRICS
    quarter = {m.metric: m.value for m in metrics}
    assert quarter == {"gross_margin_pct": 40.0, "operating_margin_pct": 20.0, "net_margin_pct": 15.0,
                       "fcf": 25.0, "fcf_margin_pct": 25.0, "net_debt": 35.0, "eps": 1.5}
    assert all((m.period_type, m.fiscal_quarter) == ("Q", 3) for m in metrics)


def test_metrics_for_trailing_twelve_months():
    values = [line_item_value(name, value, period_type="TTM", fiscal_quarter=2) for name, value in {
        "revenue": 400.0, "net_income": 60.0, "cfo": 100.0, "capex": 20.0, "diluted_shares": 12.0,
    }.items()]
    metrics = compute_metrics(values)

    assert {m.metric for m in metrics} == INTERIM_METRICS
    assert metric(metrics, "fcf_margin_pct", period_type="TTM", fiscal_quarter=2).value == 20.0
    assert metric(metrics, "eps", period_type="TTM", fiscal_quarter=2).value == 5.0
    assert metric(metrics, "net_debt", period_type="TTM", fiscal_quarter=2).value is None


def test_metrics_are_ordered_by_period_type_then_period_then_name():
    values = [
        line_item_value("revenue", 10.0, period_type="TTM", fiscal_quarter=1),
        line_item_value("revenue", 10.0, period_type="Q", fiscal_year=2025, fiscal_quarter=1),
        line_item_value("revenue", 10.0, period_type="Q", fiscal_year=2024, fiscal_quarter=4),
        line_item_value("revenue", 10.0, period_type="Q", fiscal_year=2024, fiscal_quarter=3),
        line_item_value("revenue", 10.0, fiscal_year=2025),
        line_item_value("revenue", 10.0, fiscal_year=2024),
    ]
    metrics = compute_metrics(values)

    periods = list(dict.fromkeys((m.period_type, m.fiscal_year, m.fiscal_quarter) for m in metrics))
    assert periods == [("FY", 2024, None), ("FY", 2025, None), ("Q", 2024, 3), ("Q", 2024, 4),
                       ("Q", 2025, 1), ("TTM", 2024, 1)]
    first_period = [m.metric for m in metrics if m.period_type == "FY" and m.fiscal_year == 2024]
    assert first_period == sorted(first_period)


def revenue_series(*values: float | None) -> list[LineItemValue]:
    return [line_item_value("revenue", value, fiscal_year=2020 + offset) for offset, value in enumerate(values)]


def test_trend_up_when_every_year_rises():
    assert trend(revenue_series(1.0, 2.0, 3.0), "revenue") == "up"


def test_trend_down_when_every_year_falls():
    assert trend(revenue_series(3.0, 2.0, 1.0), "revenue") == "down"


def test_trend_mixed_when_a_fall_follows_a_rise():
    assert trend(revenue_series(394.0, 383.0, 391.0), "revenue") == "mixed"


def test_trend_needs_three_years_with_a_value():
    assert trend(revenue_series(1.0, None, 3.0), "revenue") == "insufficient_data"


def test_trend_reads_annual_values_in_fiscal_year_order_and_skips_missing_years():
    values = [*reversed(revenue_series(1.0, None, 2.0, 3.0)),
              line_item_value("revenue", 0.5, period_type="Q", fiscal_year=2024, fiscal_quarter=1),
              line_item_value("net_income", 0.0, fiscal_year=2024)]
    assert trend(values, "revenue") == "up"


def test_net_debt_counts_a_not_reported_current_debt_as_zero_and_says_so():
    values = [*annual_values(long_term_debt=900.0, cash=300.0, short_term_investments=100.0),
              line_item_value("current_debt", None, status="not_reported")]
    net_debt = metric(compute_metrics(values), "net_debt")
    assert (net_debt.value, net_debt.inputs_not_reported) == (500.0, ("current_debt",))


def test_a_not_reported_receivable_is_never_counted_as_zero():
    values = [*annual_values(revenue=1000.0), line_item_value("receivables", None, status="not_reported")]
    dso = metric(compute_metrics(values), "dso_days")
    assert (dso.value, dso.inputs_not_reported) == (None, ())


def test_an_unmapped_input_still_leaves_the_metric_empty():
    values = annual_values(long_term_debt=900.0, current_debt=None, cash=300.0, short_term_investments=100.0)
    net_debt = metric(compute_metrics(values), "net_debt")
    assert (net_debt.value, net_debt.inputs_not_reported) == (None, ())


def test_a_metric_without_a_value_names_no_input_counted_as_zero():
    values = [*annual_values(long_term_debt=900.0, cash=None, short_term_investments=100.0),
              line_item_value("current_debt", None, status="not_reported")]
    net_debt = metric(compute_metrics(values), "net_debt")
    assert (net_debt.value, net_debt.inputs_not_reported) == (None, ())


def test_a_not_reported_quarter_counts_as_zero_in_quarterly_net_debt():
    quarter = {"period_type": "Q", "fiscal_quarter": 2}
    values = [line_item_value("long_term_debt", 900.0, **quarter), line_item_value("cash", 300.0, **quarter),
              line_item_value("short_term_investments", None, status="not_reported", **quarter),
              line_item_value("current_debt", None, status="not_reported", **quarter)]
    net_debt = metric(compute_metrics(values), "net_debt", period_type="Q", fiscal_quarter=2)
    assert (net_debt.value, net_debt.inputs_not_reported) == (600.0, ("current_debt", "short_term_investments"))


@pytest.mark.parametrize(("status", "amount", "expected"), [
    ("not_disclosed", None, None),
    ("resolved", 0.0, 500.0),
    ("resolved", 75.0, 575.0),
])
def test_a_combined_debt_balance_cannot_stand_in_for_an_explicit_zero(status, amount, expected):
    values = [*annual_values(long_term_debt=900.0, cash=300.0, short_term_investments=100.0),
              line_item_value("current_debt", amount, status=status)]

    net_debt = metric(compute_metrics(values), "net_debt")

    assert (net_debt.value, net_debt.inputs_not_reported) == (expected, ())
