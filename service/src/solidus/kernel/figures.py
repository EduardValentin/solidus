from dataclasses import dataclass
from datetime import date
from typing import Literal

FigureSourceName = Literal["line_item", "metric", "breakdown", "text_figure", "kpi", "projection"]
PeriodType = Literal["FY", "Q", "TTM"]
PERIOD_TYPES: tuple[PeriodType, ...] = ("FY", "Q", "TTM")


@dataclass(frozen=True)
class FigureAddress:
    company: str
    source: FigureSourceName
    name: str
    period_type: PeriodType


@dataclass(frozen=True)
class FigurePoint:
    fiscal_year: int
    fiscal_quarter: int | None
    period_end: date | None
    value: float | None
    status: str


@dataclass(frozen=True)
class FigureSeries:
    address: FigureAddress
    label: str
    unit: str
    points: tuple[FigurePoint, ...]
