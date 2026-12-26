from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from solidus.kernel.records import (
    BreakdownFigure,
    FiledRow,
    InsiderTransaction,
    LineItemValue,
    MetricValue,
    ProjectionCase,
)
from solidus.kernel.year_end_changes import YearEndChange


@dataclass(frozen=True)
class CompanyData:
    ticker: str
    name: str
    values: Sequence[LineItemValue]
    metrics: Sequence[MetricValue]
    labels: Mapping[str, str] = field(default_factory=dict)
    year_end_changes: Sequence[YearEndChange] = ()


@dataclass(frozen=True)
class ReportData:
    company: CompanyData
    peers: Sequence[CompanyData]
    presented: Mapping[str, Sequence[FiledRow]]
    breakdown_figures: Sequence[BreakdownFigure]
    stored_breakdowns: Collection[str]
    insider_transactions: Sequence[InsiderTransaction]
    projections: Sequence[ProjectionCase] = ()
