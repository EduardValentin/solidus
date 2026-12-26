from typing import Literal

from pydantic import BaseModel


class SectionToRenew(BaseModel):
    key: str
    title: str
    why: Literal["new", "needs renewal"]
    rests_on: str | None
    selected: bool


class JudgmentToRenew(BaseModel):
    target: str
    title: str
    rests_on: str | None
    selected: bool


class WaitingKpiAnswer(BaseModel):
    name: str
    label: str


class QuarterUpdatePreview(BaseModel):
    company: str
    offered: bool
    reason: str | None
    quarter: str | None
    period_end: str | None
    sections: list[SectionToRenew]
    judgments: list[JudgmentToRenew]
    kpis_waiting: list[WaitingKpiAnswer]
    annual_report_items: int
    annual_report_note: str | None
    budget_usd: float
