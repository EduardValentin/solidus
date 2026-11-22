from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from research_data.aggregate.claims import NOT_REPORTED
from research_data.domain.records import LineItemValue, MetricValue

DAYS_IN_YEAR = 365
PERIOD_TYPE_ORDER = {"FY": 0, "Q": 1, "TTM": 2}
TREND_MIN_YEARS = 3
ZERO_WHEN_NOT_REPORTED = frozenset({"long_term_debt", "current_debt", "short_term_investments"})

Figures = Mapping[str, float]


@dataclass(frozen=True)
class _Formula:
    metric: str
    inputs: tuple[str, ...]
    compute: Callable[[Figures], float | None]


def _inputs(*groups: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(name for group in groups for name in group))


def _ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def _pct(numerator: float | None, denominator: float | None) -> float | None:
    ratio = _ratio(numerator, denominator)
    return None if ratio is None else ratio * 100.0


def _days(numerator: float | None, denominator: float | None) -> float | None:
    ratio = _ratio(numerator, denominator)
    return None if ratio is None else ratio * DAYS_IN_YEAR


FCF = ("cfo", "capex")
EBITDA = ("operating_income", "depreciation_amortization")
TAX_RATE = ("income_tax_expense", "pretax_income")
NOPAT = _inputs(("operating_income",), TAX_RATE)
TOTAL_DEBT = ("long_term_debt", "current_debt")
NET_DEBT = _inputs(TOTAL_DEBT, ("cash", "short_term_investments"))
INVESTED_CAPITAL = _inputs(TOTAL_DEBT, ("book_equity", "cash", "short_term_investments"))


def _fcf(f: Figures) -> float:
    return f["cfo"] - f["capex"]


def _ebitda(f: Figures) -> float:
    return f["operating_income"] + f["depreciation_amortization"]


def _positive_ebitda(f: Figures) -> float | None:
    ebitda = _ebitda(f)
    return ebitda if ebitda > 0 else None


def _tax_rate(f: Figures) -> float | None:
    return _ratio(f["income_tax_expense"], f["pretax_income"])


def _nopat(f: Figures) -> float | None:
    tax_rate = _tax_rate(f)
    return None if tax_rate is None else f["operating_income"] * (1 - tax_rate)


def _total_debt(f: Figures) -> float:
    return f["long_term_debt"] + f["current_debt"]


def _net_debt(f: Figures) -> float:
    return _total_debt(f) - f["cash"] - f["short_term_investments"]


def _invested_capital(f: Figures) -> float:
    return _total_debt(f) + f["book_equity"] - f["cash"] - f["short_term_investments"]


_FORMULAS = (
    _Formula("gross_margin_pct", ("gross_profit", "revenue"), lambda f: _pct(f["gross_profit"], f["revenue"])),
    _Formula("gross_margin_pct", ("revenue", "cost_of_revenue"),
             lambda f: _pct(f["revenue"] - f["cost_of_revenue"], f["revenue"])),
    _Formula("operating_margin_pct", ("operating_income", "revenue"),
             lambda f: _pct(f["operating_income"], f["revenue"])),
    _Formula("net_margin_pct", ("net_income", "revenue"), lambda f: _pct(f["net_income"], f["revenue"])),
    _Formula("ebitda", EBITDA, _ebitda),
    _Formula("ebitda_margin_pct", _inputs(EBITDA, ("revenue",)), lambda f: _pct(_ebitda(f), f["revenue"])),
    _Formula("effective_tax_rate_pct", TAX_RATE, lambda f: _pct(f["income_tax_expense"], f["pretax_income"])),
    _Formula("nopat", NOPAT, _nopat),
    _Formula("total_debt", TOTAL_DEBT, _total_debt),
    _Formula("net_debt", NET_DEBT, _net_debt),
    _Formula("invested_capital", INVESTED_CAPITAL, _invested_capital),
    _Formula("balance_sheet_gap", ("total_assets", "total_liabilities", "book_equity"),
             lambda f: f["total_assets"] - f["total_liabilities"] - f["book_equity"]),
    _Formula("fcf", FCF, _fcf),
    _Formula("fcf_margin_pct", _inputs(FCF, ("revenue",)), lambda f: _pct(_fcf(f), f["revenue"])),
    _Formula("sbc_pct_of_revenue", ("sbc", "revenue"), lambda f: _pct(f["sbc"], f["revenue"])),
    _Formula("eps", ("net_income", "diluted_shares"), lambda f: _ratio(f["net_income"], f["diluted_shares"])),
    _Formula("fcf_per_share", _inputs(FCF, ("diluted_shares",)),
             lambda f: _ratio(_fcf(f), f["diluted_shares"])),
    _Formula("book_value_per_diluted_share", ("book_equity", "diluted_shares"),
             lambda f: _ratio(f["book_equity"], f["diluted_shares"])),
    _Formula("net_debt_to_ebitda", _inputs(NET_DEBT, EBITDA), lambda f: _ratio(_net_debt(f), _positive_ebitda(f))),
    _Formula("ebitda_to_interest", _inputs(EBITDA, ("interest_expense",)),
             lambda f: _ratio(_positive_ebitda(f), f["interest_expense"])),
    _Formula("roic_pct", _inputs(NOPAT, INVESTED_CAPITAL), lambda f: _pct(_nopat(f), _invested_capital(f))),
    _Formula("roe_pct", ("net_income", "book_equity"), lambda f: _pct(f["net_income"], f["book_equity"])),
    _Formula("fcf_conversion_pct", _inputs(FCF, ("net_income",)), lambda f: _pct(_fcf(f), f["net_income"])),
    _Formula("cfo_to_net_income", ("cfo", "net_income"), lambda f: _ratio(f["cfo"], f["net_income"])),
    _Formula("dso_days", ("receivables", "revenue"), lambda f: _days(f["receivables"], f["revenue"])),
    _Formula("dpo_days", ("accounts_payable", "cost_of_revenue"),
             lambda f: _days(f["accounts_payable"], f["cost_of_revenue"])),
    _Formula("deferred_revenue_days", ("deferred_revenue", "revenue"),
             lambda f: _days(f["deferred_revenue"], f["revenue"])),
    _Formula("asset_turnover", ("revenue", "total_assets"), lambda f: _ratio(f["revenue"], f["total_assets"])),
)

INTERIM_METRICS = frozenset({
    "gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf", "fcf_margin_pct", "net_debt", "eps",
})


def _routes(formulas: Sequence[_Formula]) -> dict[str, tuple[_Formula, ...]]:
    routes: dict[str, tuple[_Formula, ...]] = {}
    for formula in formulas:
        routes[formula.metric] = (*routes.get(formula.metric, ()), formula)
    return routes


_INTERIM_ROUTES = _routes([f for f in _FORMULAS if f.metric in INTERIM_METRICS])
ROUTES_BY_PERIOD_TYPE = {"FY": _routes(_FORMULAS), "Q": _INTERIM_ROUTES, "TTM": _INTERIM_ROUTES}

Period = tuple[str, int, int | None]


def _evaluate(routes: tuple[_Formula, ...], figures: Figures) -> tuple[float | None, tuple[str, ...]]:
    for formula in routes:
        if all(name in figures for name in formula.inputs):
            return formula.compute(figures), formula.inputs
    return None, routes[0].inputs


def _period_order(period: Period) -> tuple[int, int, int]:
    period_type, fiscal_year, fiscal_quarter = period
    return PERIOD_TYPE_ORDER[period_type], fiscal_year, fiscal_quarter or 0


def _counted_as_zero(value: LineItemValue) -> bool:
    return value.status == NOT_REPORTED and value.line_item in ZERO_WHEN_NOT_REPORTED


def compute_metrics(values: Sequence[LineItemValue]) -> list[MetricValue]:
    figures_by_period: dict[Period, dict[str, float]] = {}
    zeroed_by_period: dict[Period, set[str]] = {}
    for value in values:
        period = (value.period_type, value.fiscal_year, value.fiscal_quarter)
        figures = figures_by_period.setdefault(period, {})
        if value.value is not None:
            figures[value.line_item] = value.value
        elif _counted_as_zero(value):
            figures[value.line_item] = 0.0
            zeroed_by_period.setdefault(period, set()).add(value.line_item)

    metrics = []
    for period in sorted(figures_by_period, key=_period_order):
        figures = figures_by_period[period]
        zeroed = zeroed_by_period.get(period, set())
        for name, routes in sorted(ROUTES_BY_PERIOD_TYPE[period[0]].items()):
            value, inputs = _evaluate(routes, figures)
            evaluated = all(input_name in figures for input_name in inputs)
            not_reported = tuple(input_name for input_name in inputs if input_name in zeroed) if evaluated else ()
            metrics.append(MetricValue(name, *period, value, inputs, not_reported))
    return metrics


def trend(values: Sequence[LineItemValue], line_item: str) -> str:
    annual = sorted(
        (v for v in values if v.line_item == line_item and v.period_type == "FY" and v.value is not None),
        key=lambda v: v.fiscal_year,
    )
    series = [v.value for v in annual]
    if len(series) < TREND_MIN_YEARS:
        return "insufficient_data"
    steps = list(pairwise(series))
    if all(later > earlier for earlier, later in steps):
        return "up"
    if all(later < earlier for earlier, later in steps):
        return "down"
    return "mixed"
