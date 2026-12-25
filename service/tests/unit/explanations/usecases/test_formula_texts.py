from datetime import date

import pytest

from solidus.explanations.usecases.facade import entries
from solidus.figures.facade import evaluate, GROWTH_FIGURES, growth_metrics, names, parse
from solidus.figures.metrics import ROUTES_BY_PERIOD_TYPE
from solidus.kernel.facade import LineItemValue, METRIC_NAMES, MetricValue, REGISTRY

ROUTES = ROUTES_BY_PERIOD_TYPE["FY"]
GROWTH_NAMES = {f"{figure}_growth_pct" for figure in GROWTH_FIGURES}
COMPOUND_NAMES = set(METRIC_NAMES) - set(ROUTES) - GROWTH_NAMES
FIXTURE = {name: 100.0 + 7.0 * position for position, name in enumerate(REGISTRY)}


def _routes_with_texts():
    return [
        pytest.param(route, text, id=f"{metric}-{position}")
        for metric, routes in ROUTES.items()
        for position, (route, text) in enumerate(zip(routes, entries("metric")[metric].formulas, strict=True))
    ]


@pytest.mark.parametrize("route,text", _routes_with_texts())
def test_each_text_names_exactly_the_inputs_of_its_route(route, text):
    assert set(names(parse(text))) == set(route.inputs)


@pytest.mark.parametrize("route,text", _routes_with_texts())
def test_each_text_computes_what_its_route_computes(route, text):
    computed = route.compute(FIXTURE)
    assert computed is not None
    assert evaluate(parse(text), FIXTURE, {}) == pytest.approx(computed)


def _annual(figure, year, value):
    return LineItemValue(figure, "FY", year, None, date(year, 12, 31), value, "resolved", None, "")


@pytest.mark.parametrize("figure", GROWTH_FIGURES)
def test_the_growth_text_computes_the_growth_metric(figure):
    earlier, later = 80.0, 100.0
    if figure in ("eps", "fcf"):
        values = []
        metrics = [MetricValue(figure, "FY", year, None, value, ())
                   for year, value in ((2024, earlier), (2025, later))]
    else:
        values = [_annual(figure, 2024, earlier), _annual(figure, 2025, later)]
        metrics = []
    [row] = [r for r in growth_metrics(values, metrics)
             if (r.metric, r.fiscal_year) == (f"{figure}_growth_pct", 2025)]
    [text] = entries("metric")[f"{figure}_growth_pct"].formulas
    formula = parse(text)
    assert set(names(formula)) == set(row.inputs)
    assert evaluate(formula, {figure: later}, {figure: earlier}) == pytest.approx(row.value)


def test_only_the_compound_growth_metrics_have_no_text():
    assert len(COMPOUND_NAMES) == 15
    assert {name for name, found in entries("metric").items() if not found.formulas} == COMPOUND_NAMES
