from datetime import date

from solidus.figures.growth import growth_metrics
from solidus.figures.metrics import compute_metrics, ROUTES_BY_PERIOD_TYPE
from solidus.kernel.figure_names import LINE_ITEM_NAMES, METRIC_NAMES, METRIC_UNITS, short_label
from solidus.kernel.line_items import REGISTRY
from solidus.kernel.records import LineItemValue


def test_every_line_item_and_metric_has_a_plain_name():
    values = [LineItemValue("revenue", "FY", year, None, date(year, 8, 31), 100.0 * year, "resolved", None, "")
              for year in range(2020, 2027)]
    produced = {m.metric for m in compute_metrics(values)} | {m.metric for m in growth_metrics(values, [])}

    assert set(LINE_ITEM_NAMES) == set(REGISTRY)
    assert produced | set(ROUTES_BY_PERIOD_TYPE["FY"]) <= set(METRIC_NAMES)
    assert {"revenue_growth_3y_pct", "fcf_growth_window_pct"} <= set(METRIC_NAMES)


def test_no_plain_name_contains_a_tag_or_an_underscore():
    for name in [*LINE_ITEM_NAMES.values(), *METRIC_NAMES.values()]:
        assert "_" not in name and ":" not in name


def test_a_percentage_name_says_what_it_measures():
    assert METRIC_NAMES["gross_margin_pct"] == "Gross margin (gross profit as a share of revenue)"
    assert METRIC_NAMES["revenue_growth_pct"] == "Revenue growth against the prior year"


GROWTH_UNITS = {f"{figure}_{suffix}": "percent"
                for figure in ("revenue", "operating_income", "net_income", "eps", "fcf")
                for suffix in ("growth_pct", "growth_3y_pct", "growth_5y_pct", "growth_window_pct")}

EXPECTED_UNITS = {
    "gross_margin_pct": "percent",
    "operating_margin_pct": "percent",
    "net_margin_pct": "percent",
    "ebitda": "USD",
    "ebitda_margin_pct": "percent",
    "effective_tax_rate_pct": "percent",
    "nopat": "USD",
    "total_debt": "USD",
    "net_debt": "USD",
    "invested_capital": "USD",
    "balance_sheet_gap": "USD",
    "fcf": "USD",
    "fcf_margin_pct": "percent",
    "sbc_pct_of_revenue": "percent",
    "eps": "USD per share",
    "fcf_per_share": "USD per share",
    "book_value_per_diluted_share": "USD per share",
    "net_debt_to_ebitda": "ratio",
    "ebitda_to_interest": "ratio",
    "roic_pct": "percent",
    "roe_pct": "percent",
    "fcf_conversion_pct": "percent",
    "cfo_to_net_income": "ratio",
    "dso_days": "days",
    "dpo_days": "days",
    "deferred_revenue_days": "days",
    "asset_turnover": "ratio",
    **GROWTH_UNITS,
}


def test_every_metric_that_can_be_produced_states_its_unit():
    values = [LineItemValue(item, period_type, year, quarter, date(year, 8, 31), 100.0 * year, "resolved", None, "")
              for item in REGISTRY
              for year in range(2020, 2027)
              for period_type, quarter in (("FY", None), ("Q", 1), ("TTM", 1))]
    metrics = compute_metrics(values)
    produced = {m.metric for m in metrics} | {m.metric for m in growth_metrics(values, metrics)}

    assert set(METRIC_UNITS) == set(METRIC_NAMES) == produced


def test_each_metric_has_the_unit_of_what_it_measures():
    assert METRIC_UNITS == EXPECTED_UNITS


def test_a_short_label_drops_the_explanation_in_brackets():
    assert short_label("Diluted shares (millions)") == "Diluted shares"
    assert short_label(METRIC_NAMES["gross_margin_pct"]) == "Gross margin"
    assert short_label("Revenue") == "Revenue"
