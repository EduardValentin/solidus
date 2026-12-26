from typing import Any, Literal

from pydantic import BaseModel, Field

from solidus.interfaces.wire.facade import descriptions
from solidus.research_items.ports.facade import (
    Finding,
    ItemStatus,
    JudgmentLevel,
    RenewedBy,
    Source,
    Stamp,
)


class SectionSave(BaseModel):
    key: str = Field(description=descriptions.SECTION_KEY)
    body: str = Field(description=descriptions.SECTION_BODY)


class SourceGiven(BaseModel):
    kind: str = Field("", description=descriptions.SOURCE_KIND)
    ref: str = Field("", description=descriptions.SOURCE_REF)
    note: str = Field("", description=descriptions.SOURCE_NOTE)


class JudgmentSave(BaseModel):
    target: str = Field(description=descriptions.JUDGMENT_TARGET)
    level: str = Field(description=descriptions.JUDGMENT_LEVEL)
    text: str = Field(description=descriptions.JUDGMENT_TEXT)
    sources: list[SourceGiven] = Field(description=descriptions.JUDGMENT_SOURCES)


class JudgmentConfirm(BaseModel):
    target: str = Field(description=descriptions.JUDGMENT_TARGET)


class SavedItem(BaseModel):
    item: str
    title: str
    status: ItemStatus
    findings: list[Finding]
    words: int
    word_limit: int
    period_end: str
    annual_fiscal_year: int


class SavedJudgment(SavedItem):
    level: JudgmentLevel


class ConfirmedJudgment(SavedJudgment):
    confirmed_at: str


class ResearchItem(BaseModel):
    item: str
    kind: Literal["section", "judgment"]
    title: str
    state: Literal["missing"] | ItemStatus
    level: JudgmentLevel | None
    shown_with: str | None
    renewed_by: RenewedBy
    needs_renewal: bool
    rests_on: str | None
    findings_count: int
    words: int | None
    saved_at: str | None
    run_id: int | None
    text: str | None = None
    sources: list[Source] = []
    findings: list[Finding] = []
    fields: dict[str, Any] = {}


class VerdictSave(BaseModel):
    business_fundamentals: str = Field(description=descriptions.BUSINESS_FUNDAMENTALS)
    management: str = Field(description=descriptions.VERDICT_MANAGEMENT)
    body: str = Field(description=descriptions.VERDICT_BODY)


Judged = Literal["passes", "fails"]
Conclusion = Literal["investable", "uninvestable"]


class SavedVerdict(SavedItem):
    business_fundamentals: Judged
    management: Judged
    conclusion: Conclusion


class VerdictReturns(BaseModel):
    bull: float | None
    base: float | None
    bear: float | None


class Verdict(BaseModel):
    company: str
    state: Literal["missing"] | ItemStatus
    conclusion: Conclusion | None
    business_fundamentals: Judged | None
    management: Judged | None
    lens: str | None
    body: str | None
    findings: list[Finding]
    needs_renewal: bool
    rests_on: str | None
    returns: VerdictReturns
    returns_note: str
    projection_changed_since: bool


class ResearchList(BaseModel):
    latest: Stamp | None
    items: list[ResearchItem]
    more: int
