import math
from dataclasses import dataclass, fields

from research_data.domain.records import PROJECTED_YEARS, ProjectionAssumptions, ProjectionBase, ProjectionYear

ASSUMPTION_NAMES = tuple(field.name for field in fields(ProjectionAssumptions))
RATES_ABOVE_MINUS_100 = (
    "revenue_growth_pct_year1", "revenue_growth_pct_year5", "share_count_change_pct", "dividend_growth_pct")
MAXIMUM_RATE = 1000
MAXIMUM_MULTIPLE = 1000
MAXIMUM_DIVIDEND = 1000000
LARGEST_FIGURE = 1e15
TOO_LARGE = ("the assumptions give figures too large to show; lower the growth rates or the multiple, "
             "or raise the share count change")
MARGINS = ("net_margin_pct_year1", "net_margin_pct_year5", "fcf_margin_pct_year1", "fcf_margin_pct_year5")


@dataclass(frozen=True)
class ProjectedCase:
    years: tuple[ProjectionYear, ...]
    dividends_per_share_total: float
    share_price_year5: float | None
    yearly_return_pct: float | None


def _is_number(value: object) -> bool:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _range_problem(name: str, value: float) -> str | None:
    if name in RATES_ABOVE_MINUS_100 and not -100 < value <= MAXIMUM_RATE:
        return f"{name} must be above -100 and at most {MAXIMUM_RATE}"
    if name in MARGINS and not -100 <= value <= 100:
        return f"{name} must be between -100 and 100"
    if name == "pe_year5" and not 0 < value <= MAXIMUM_MULTIPLE:
        return f"pe_year5 must be above 0 and at most {MAXIMUM_MULTIPLE}"
    if name == "dividend_per_share_year1" and not 0 <= value <= MAXIMUM_DIVIDEND:
        return f"dividend_per_share_year1 must be between 0 and {MAXIMUM_DIVIDEND}"
    return None


def read_assumptions(raw: object) -> tuple[ProjectionAssumptions | None, list[str]]:
    if not isinstance(raw, dict):
        return None, [f"assumptions must be an object with these numbers: {', '.join(ASSUMPTION_NAMES)}"]
    reasons = [f"{name} is missing" for name in ASSUMPTION_NAMES if name not in raw]
    reasons += [f"{name} is not an assumption" for name in raw if name not in ASSUMPTION_NAMES]
    present = [name for name in ASSUMPTION_NAMES if name in raw]
    reasons += [f"{name} must be a number" for name in present if not _is_number(raw[name])]
    numeric = [name for name in present if _is_number(raw[name])]
    reasons += [problem for name in numeric if (problem := _range_problem(name, raw[name]))]
    if reasons:
        return None, reasons
    return ProjectionAssumptions(**{name: float(raw[name]) for name in ASSUMPTION_NAMES}), []


def _step(first: float, last: float, year: int) -> float:
    return first + (last - first) * (year - 1) / (PROJECTED_YEARS - 1)


def _yearly_return_pct(price_year5: float, dividends: float, price: float) -> float:
    return (((price_year5 + dividends) / price) ** (1 / PROJECTED_YEARS) - 1) * 100.0


def project(base: ProjectionBase, assumptions: ProjectionAssumptions) -> ProjectedCase:
    a = assumptions
    revenue, shares = base.year.revenue, base.year.diluted_shares
    years = []
    for n in range(1, PROJECTED_YEARS + 1):
        growth = _step(a.revenue_growth_pct_year1, a.revenue_growth_pct_year5, n)
        net_margin = _step(a.net_margin_pct_year1, a.net_margin_pct_year5, n)
        fcf_margin = _step(a.fcf_margin_pct_year1, a.fcf_margin_pct_year5, n)
        revenue *= 1 + growth / 100.0
        shares *= 1 + a.share_count_change_pct / 100.0
        net_income = revenue * net_margin / 100.0
        years.append(ProjectionYear(
            fiscal_year=base.year.fiscal_year + n, revenue=revenue, diluted_shares=shares,
            revenue_growth_pct=growth, net_margin_pct=net_margin, net_income=net_income,
            fcf_margin_pct=fcf_margin, fcf=revenue * fcf_margin / 100.0, eps=net_income / shares,
            dividend_per_share=a.dividend_per_share_year1 * (1 + a.dividend_growth_pct / 100.0) ** (n - 1)))
    dividends = sum(year.dividend_per_share for year in years)
    eps_year5 = years[-1].eps
    price_year5 = eps_year5 * a.pe_year5 if eps_year5 > 0 else None
    return_pct = None if price_year5 is None else _yearly_return_pct(price_year5, dividends, base.price)
    return ProjectedCase(tuple(years), dividends, price_year5, return_pct)


def unshowable_figures(case: ProjectedCase) -> list[str]:
    figures = [case.dividends_per_share_total, case.share_price_year5, case.yearly_return_pct]
    for year in case.years:
        figures += [getattr(year, field.name) for field in fields(year)]
    numbers = [figure for figure in figures if figure is not None]
    return [TOO_LARGE] if any(not math.isfinite(n) or abs(n) >= LARGEST_FIGURE for n in numbers) else []
