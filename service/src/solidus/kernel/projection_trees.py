from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from solidus.kernel.figures import FigureAddress

Better = Literal["higher", "lower"]
NODE_UNITS = ("USD", "USD per share", "percent", "ratio", "shares", "days", "count")
REQUIRED_NODES = (
    "revenue",
    "gross_profit",
    "operating_profit",
    "net_income",
    "free_cash_flow",
    "diluted_shares",
    "exit_multiple",
    "dividend_per_share",
)
DERIVED_FIGURES = {
    "gross_margin_pct": "percent",
    "operating_margin_pct": "percent",
    "net_margin_pct": "percent",
    "fcf_margin_pct": "percent",
    "revenue_growth_pct": "percent",
    "net_income_growth_pct": "percent",
    "eps": "USD per share",
}
CASE_FIGURES = {"share_price": "USD per share", "yearly_return_pct": "percent"}
RESERVED_NAMES = (*DERIVED_FIGURES, *CASE_FIGURES, "prior")


@dataclass(frozen=True)
class ProjectionNode:
    name: str
    label: str
    unit: str
    formula: str | None = None
    reported: FigureAddress | None = None
    better: Better = "higher"
    base_value: float | None = None


@dataclass(frozen=True)
class ProjectionTree:
    company: str
    base_fiscal_year: int
    nodes: tuple[ProjectionNode, ...]


@dataclass(frozen=True)
class CaseValues:
    scenario: str
    values: Mapping[str, tuple[float, ...]]


@dataclass(frozen=True)
class ProjectedYear:
    fiscal_year: int
    figures: Mapping[str, float | None]


@dataclass(frozen=True)
class TreeProjection:
    scenario: str
    years: tuple[ProjectedYear, ...]
    dividends_per_share_total: float
    share_price: float | None
    yearly_return_pct: float | None


class ProjectionRefused(ValueError):
    def __init__(self, reasons: Sequence[str]) -> None:
        self.reasons = tuple(reasons)
        super().__init__("; ".join(self.reasons))
