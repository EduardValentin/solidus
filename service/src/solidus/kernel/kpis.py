from dataclasses import dataclass
from typing import Literal

KPI_PERIOD_TYPES = ("FY", "Q")
KPI_DOCUMENT_KINDS = ("press_release", "annual_report_business", "annual_report_management_discussion",
                      "annual_report_notes", "web")

KpiOrigin = Literal["rule", "agent"]


@dataclass(frozen=True)
class KpiDefinition:
    company: str
    name: str
    label: str
    meaning: str
    unit: str
    period_type: Literal["FY", "Q"]
    where_reported: str


@dataclass(frozen=True)
class KpiValue:
    company: str
    name: str
    fiscal_year: int
    fiscal_quarter: int | None
    value: float
    number_as_written: str
    scale: str
    document: str
    passage: str | None
    passage_sha256: str
    scale_passage: str | None
    row_label: str | None
    cell_position: int | None
    origin: KpiOrigin
