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


@dataclass(frozen=True)
class CompanyData:
    ticker: str
    name: str
    values: Sequence[LineItemValue]
    metrics: Sequence[MetricValue]
    labels: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ReportData:
    company: CompanyData
    peers: Sequence[CompanyData]
    presented: Mapping[str, Sequence[FiledRow]]
    breakdown_figures: Sequence[BreakdownFigure]
    stored_breakdowns: Collection[str]
    insider_transactions: Sequence[InsiderTransaction]
    projections: Sequence[ProjectionCase] = ()
