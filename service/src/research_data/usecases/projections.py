from contextlib import closing
from dataclasses import dataclass

from research_data.aggregate.projections import ASSUMPTION_NAMES, project, read_assumptions
from research_data.domain.records import (
    PROJECTION_CASES,
    PROJECTION_STAGES,
    LineItemValue,
    MetricValue,
    ProjectionBase,
    ProjectionCase,
    ProjectionYear,
)
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.context import ServiceContext
from research_data.usecases.errors import DatabaseBusy

ANNUAL = "FY"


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
    context: ServiceContext, *, subject: str, case: str, stage: str, assumptions: object,
) -> ProjectionResult:
    try:
        subject = ticker_symbol(subject)
    except InvalidTicker as error:
        return _rejected(case, stage, [str(error)])
    read, assumption_problems = read_assumptions(assumptions)
    problems = [*_unknown(case, "case", PROJECTION_CASES), *_unknown(stage, "stage", PROJECTION_STAGES),
                *assumption_problems]
    if problems:
        return _rejected(case, stage, problems)
    try:
        if not context.has_collected(subject):
            return _rejected(case, stage, [f"{subject} has not been collected"])
        with closing(context.read_store(subject)) as reader:
            quote = reader.price(subject)
            values = reader.line_item_values(subject)
            metrics = reader.metrics(subject)
        if quote is None:
            return _rejected(case, stage, [f"{subject} has no closing price; collect it with collect_price"])
        year = _base_year(subject, values, metrics)
        if isinstance(year, list):
            return _rejected(case, stage, year)
        base = ProjectionBase(year, quote.close, quote.as_of)
        projected = project(base, read)
        stored = ProjectionCase(
            case, stage, read, base, projected.years, projected.dividends_per_share_total,
            projected.share_price_year5, projected.yearly_return_pct, context.now())
        with closing(context.store(subject)) as store:
            with store.transaction():
                store.replace_projection_case(subject, stored)
    except DatabaseBusy as error:
        return _rejected(case, stage, [str(error)])
    return ProjectionResult(True, [], case, stage, stored)


def _unknown(value: str, noun: str, allowed: tuple[str, ...]) -> list[str]:
    return [] if value in allowed else [f"{value} is not a {noun}; use one of {', '.join(allowed)}"]


def _rejected(case: str, stage: str, reasons: list[str]) -> ProjectionResult:
    return ProjectionResult(False, reasons, case, stage)


def _base_year(
    subject: str, values: list[LineItemValue], metrics: list[MetricValue],
) -> ProjectionYear | list[str]:
    annual_values = [row for row in values if row.period_type == ANNUAL]
    if not annual_values:
        return [f"{subject} has no annual figures"]
    fiscal_year = max(row.fiscal_year for row in annual_values)
    line_items = {row.line_item: row.value for row in annual_values if row.fiscal_year == fiscal_year}
    figures = {row.metric: row.value for row in metrics
               if row.period_type == ANNUAL and row.fiscal_year == fiscal_year}
    unresolved = []
    if line_items.get("revenue") is None:
        unresolved.append(f"{subject}'s revenue for FY{fiscal_year} is not resolved")
    if line_items.get("diluted_shares") is None:
        unresolved.append(f"{subject}'s diluted share count for FY{fiscal_year} is not resolved")
    if unresolved:
        return unresolved
    return ProjectionYear(
        fiscal_year=fiscal_year, revenue=line_items["revenue"], diluted_shares=line_items["diluted_shares"],
        revenue_growth_pct=figures.get("revenue_growth_pct"), net_margin_pct=figures.get("net_margin_pct"),
        net_income=line_items.get("net_income"), fcf_margin_pct=figures.get("fcf_margin_pct"),
        fcf=figures.get("fcf"), eps=figures.get("eps"), dividend_per_share=None)
