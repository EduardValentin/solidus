from contextlib import closing
from dataclasses import dataclass
from datetime import date

from research_data.aggregate.annual import ANNUAL_REPORT_FORM
from research_data.aggregate.projections import ASSUMPTION_NAMES, project, read_assumptions, unshowable_figures
from research_data.aggregate.shares import is_split_restatement
from research_data.domain.records import (
    PROJECTION_CASES,
    PROJECTION_STAGES,
    Filing,
    LineItemValue,
    MetricValue,
    ProjectionBase,
    ProjectionCase,
    ProjectionYear,
    Split,
)
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.context import ServiceContext
from research_data.usecases.errors import DatabaseBusy

ANNUAL = "FY"
ANNUAL_REPORT_FORMS = (ANNUAL_REPORT_FORM, f"{ANNUAL_REPORT_FORM}/A")
REVENUE = "revenue"
DILUTED_SHARES = "diluted_shares"


@dataclass(frozen=True)
class ProjectionResult:
    accepted: bool
    reasons: list[str]
    case: str
    stage: str
    stored: ProjectionCase | None = None

    def to_dict(self) -> dict:
        stored = self.stored
        year_five = None if stored is None else {
            "revenue": stored.years[-1].revenue, "eps": stored.years[-1].eps,
            "share_price": stored.share_price_year5, "yearly_return_pct": stored.yearly_return_pct}
        return {
            "accepted": self.accepted, "reasons": list(self.reasons), "case": self.case, "stage": self.stage,
            "base_fiscal_year": None if stored is None else stored.base.year.fiscal_year,
            "price": None if stored is None else stored.base.price,
            "price_as_of": None if stored is None else stored.base.price_as_of.isoformat(),
            "year_five": year_five,
        }


def compute_projections(
    context: ServiceContext, *, company: str, case: str, stage: str, assumptions: object,
) -> ProjectionResult:
    try:
        company = ticker_symbol(company)
    except InvalidTicker as error:
        return _rejected(case, stage, [str(error)])
    read, assumption_problems = read_assumptions(assumptions)
    problems = [*_unknown(case, "case", PROJECTION_CASES), *_unknown(stage, "stage", PROJECTION_STAGES),
                *assumption_problems]
    if problems:
        return _rejected(case, stage, problems)
    try:
        if not context.has_collected(company):
            return _rejected(case, stage, [f"{company} has not been collected"])
        with closing(context.read_store()) as reader, reader.transaction():
            quote = reader.price(company)
            values = reader.line_item_values(company)
            metrics = reader.metrics(company)
            splits = reader.splits(company)
            filings = reader.filings(company)
        if quote is None:
            return _rejected(case, stage, [f"{company} has no closing price; collect it with collect_price"])
        latest = _latest_annual(values)
        if not latest:
            return _rejected(case, stage, [f"{company} has no annual figures"])
        problems = _base_problems(company, latest)
        if problems:
            return _rejected(case, stage, problems)
        shares = latest[DILUTED_SHARES]
        split_problem = _split_problem(company, shares, _splits_after_the_report(shares, splits, filings))
        if split_problem:
            return _rejected(case, stage, [split_problem])
        year = _base_year(latest, metrics)
        base = ProjectionBase(year, quote.close, quote.as_of)
        projected = project(base, read)
        too_large = unshowable_figures(projected)
        if too_large:
            return _rejected(case, stage, too_large)
        stored = ProjectionCase(
            case, stage, read, base, projected.years, projected.dividends_per_share_total,
            projected.share_price_year5, projected.yearly_return_pct, context.now())
        with closing(context.store()) as store, store.transaction():
            store.lock_company(company)
            store.replace_projection_case(company, stored)
    except DatabaseBusy as error:
        return _rejected(case, stage, [str(error)])
    return ProjectionResult(True, [], case, stage, stored)


def _unknown(value: str, noun: str, allowed: tuple[str, ...]) -> list[str]:
    return [] if value in allowed else [f"{value} is not a {noun}; use one of {', '.join(allowed)}"]


def _rejected(case: str, stage: str, reasons: list[str]) -> ProjectionResult:
    return ProjectionResult(False, reasons, case, stage)


def _latest_annual(values: list[LineItemValue]) -> dict[str, LineItemValue]:
    annual = [row for row in values if row.period_type == ANNUAL]
    if not annual:
        return {}
    fiscal_year = max(row.fiscal_year for row in annual)
    return {row.line_item: row for row in annual if row.fiscal_year == fiscal_year}


def _base_problems(company: str, latest: dict[str, LineItemValue]) -> list[str]:
    problems = []
    for line_item, noun in ((REVENUE, "revenue"), (DILUTED_SHARES, "diluted share count")):
        row = latest.get(line_item)
        if row is None or row.value is None:
            problems.append(f"{company}'s {noun} for FY{_fiscal_year(latest)} is not resolved")
    if problems:
        return problems
    for line_item, noun in ((REVENUE, "revenue"), (DILUTED_SHARES, "diluted share count")):
        if latest[line_item].value <= 0:
            problems.append(f"{company}'s {noun} for FY{_fiscal_year(latest)} is not above zero")
    return problems


def _fiscal_year(latest: dict[str, LineItemValue]) -> int:
    return next(iter(latest.values())).fiscal_year


def _splits_after_the_report(shares: LineItemValue, splits: list[Split], filings: list[Filing]) -> list[date]:
    if shares.period_end is None or is_split_restatement(shares.detail):
        return []
    filed = [filing.filed for filing in filings
             if filing.form in ANNUAL_REPORT_FORMS and filing.period_end == shares.period_end]
    cutoff = min(filed, default=shares.period_end)
    return [split.date for split in splits if split.date > cutoff]


def _split_problem(company: str, shares: LineItemValue, later: list[date]) -> str | None:
    if not later:
        return None
    return (f"{company}'s share count for FY{shares.fiscal_year} is from before the share split of "
            f"{min(later).isoformat()}; collect again after the next quarterly filing")


def _base_year(latest: dict[str, LineItemValue], metrics: list[MetricValue]) -> ProjectionYear:
    fiscal_year = _fiscal_year(latest)
    figures = {row.metric: row.value for row in metrics
               if row.period_type == ANNUAL and row.fiscal_year == fiscal_year}
    net_income = latest.get("net_income")
    return ProjectionYear(
        fiscal_year=fiscal_year, revenue=latest[REVENUE].value, diluted_shares=latest[DILUTED_SHARES].value,
        revenue_growth_pct=figures.get("revenue_growth_pct"), net_margin_pct=figures.get("net_margin_pct"),
        net_income=None if net_income is None else net_income.value, fcf_margin_pct=figures.get("fcf_margin_pct"),
        fcf=figures.get("fcf"), eps=figures.get("eps"), dividend_per_share=None)
