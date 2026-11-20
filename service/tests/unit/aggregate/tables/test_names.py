from datetime import date

from research_data.aggregate.growth import growth_metrics
from research_data.aggregate.metrics import ROUTES_BY_PERIOD_TYPE, compute_metrics
from research_data.aggregate.tables.names import LINE_ITEM_NAMES, METRIC_NAMES, metric_unit
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import LineItemValue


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


def test_each_metric_has_the_unit_of_what_it_measures():
    assert metric_unit("gross_margin_pct") == "percent"
    assert metric_unit("eps") == "USD per share"
    assert metric_unit("dso_days") == "days"
    assert metric_unit("net_debt_to_ebitda") == "ratio"
    assert metric_unit("net_debt") == "USD"
