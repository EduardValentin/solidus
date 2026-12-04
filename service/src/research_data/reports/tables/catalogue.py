from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass

from research_data.reports.tables import company
from research_data.reports.tables.breakdown import revenue_breakdown
from research_data.reports.tables.company import CompanyData
from research_data.reports.tables.model import BuiltTable
from research_data.reports.tables.peers import peer_growth, peer_margins, peer_returns
from research_data.reports.tables.people import insider_transactions
from research_data.reports.tables.presented import statement_as_presented
from research_data.reports.tables.projections import (
    CASE_USAGE, projection_assumptions, projection_case, projection_summary,
)
from research_data.domain.records import BreakdownFigure, FiledRow, InsiderTransaction, ProjectionCase


@dataclass(frozen=True)
class ReportData:
    company: CompanyData
    peers: Sequence[CompanyData]
    presented: Mapping[str, Sequence[FiledRow]]
    breakdown_figures: Sequence[BreakdownFigure]
    stored_breakdowns: Collection[str]
    insider_transactions: Sequence[InsiderTransaction]
    projections: Sequence[ProjectionCase] = ()


class UnknownReportTable(ValueError):
    pass


QUARTER_TABLE = "quarter_results"
PROJECTION_CASE_TABLE = "projection_case"


def _presented(statement: str) -> Callable[[ReportData], BuiltTable]:
    return lambda data: statement_as_presented(statement, data.presented.get(statement, ()), data.company.name)


def _breakdown(name: str) -> Callable[[ReportData], BuiltTable]:
    return lambda data: revenue_breakdown(name, data.breakdown_figures, data.stored_breakdowns)


_BUILDERS: dict[str, Callable[[ReportData], BuiltTable]] = {
    "income_statement": lambda data: company.income_statement(data.company),
    "balance_sheet": lambda data: company.balance_sheet(data.company),
    "cash_flow": lambda data: company.cash_flow(data.company),
    "returns": lambda data: company.returns(data.company),
    "growth": lambda data: company.growth(data.company),
    "compound_growth": lambda data: company.compound_growth(data.company),
    "income_statement_as_presented": _presented("income"),
    "balance_sheet_as_presented": _presented("balance"),
    "cash_flow_as_presented": _presented("cash_flow"),
    "unresolved_line_items": lambda data: company.unresolved_line_items(data.company),
    "revenue_by_segment": _breakdown("segments"),
    "revenue_by_region": _breakdown("regions"),
    "revenue_by_product": _breakdown("products"),
    "revenue_by_channel": _breakdown("channels"),
    "cash_spent": lambda data: company.cash_spent(data.company),
    "insider_transactions": lambda data: insider_transactions(data.insider_transactions),
    "quarterly_results": lambda data: company.quarterly_results(data.company),
    "peer_growth": lambda data: peer_growth(data.company, data.peers),
    "peer_margins": lambda data: peer_margins(data.company, data.peers),
    "peer_returns": lambda data: peer_returns(data.company, data.peers),
    "projection_assumptions": lambda data: projection_assumptions(data.projections, data.company.ticker),
    "projection_summary": lambda data: projection_summary(data.projections, data.company.ticker),
}


@dataclass(frozen=True)
class ArgumentTable:
    build: Callable[[ReportData, str], BuiltTable]
    missing: str
    extra: str


_ARGUMENT_BUILDERS: dict[str, ArgumentTable] = {
    QUARTER_TABLE: ArgumentTable(
        lambda data, quarter: company.quarter_results(data.company, quarter),
        f"{QUARTER_TABLE} needs a quarter, such as {QUARTER_TABLE} FY2026Q2",
        f"{QUARTER_TABLE} takes one argument, a quarter such as FY2026Q2",
    ),
    PROJECTION_CASE_TABLE: ArgumentTable(
        lambda data, case: projection_case(data.projections, case, data.company.ticker), CASE_USAGE, CASE_USAGE),
}

TABLE_NAMES: tuple[str, ...] = (
    "income_statement", "balance_sheet", "cash_flow", "returns", "growth", "compound_growth",
    "income_statement_as_presented", "balance_sheet_as_presented", "cash_flow_as_presented",
    "unresolved_line_items", "revenue_by_segment", "revenue_by_region", "revenue_by_product",
    "revenue_by_channel", "cash_spent", "insider_transactions", "quarterly_results", QUARTER_TABLE,
    "peer_growth", "peer_margins", "peer_returns",
    "projection_assumptions", PROJECTION_CASE_TABLE, "projection_summary",
)


def build_table(spec: str, data: ReportData) -> BuiltTable:
    name, *arguments = spec.split() or [""]
    if name not in TABLE_NAMES:
        raise UnknownReportTable(
            f"{name or 'an empty name'} is not a report table; use one of {', '.join(TABLE_NAMES)}")
    if name in _ARGUMENT_BUILDERS:
        takes = _ARGUMENT_BUILDERS[name]
        if not arguments:
            raise ValueError(takes.missing)
        if len(arguments) > 1:
            raise ValueError(takes.extra)
        return takes.build(data, arguments[0])
    if arguments:
        raise ValueError(f"{name} takes no argument")
    return _BUILDERS[name](data)
