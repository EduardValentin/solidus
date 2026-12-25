from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

RenewedBy = Literal["quarter", "annual_report", "never"]
ItemStatus = Literal["passed", "has_findings"]
JudgmentLevel = Literal["fine", "watch", "concern"]
TargetKind = Literal["statement", "line", "panel", "kpi"]
SourceKind = Literal["figure", "document", "table"]


@dataclass(frozen=True)
class Finding:
    rule: str
    line: int
    text: str


@dataclass(frozen=True)
class Stamp:
    period_end: date
    annual_fiscal_year: int


@dataclass(frozen=True)
class Section:
    company: str
    key: str
    title: str
    body: str
    fields: Mapping[str, object]
    status: ItemStatus
    findings: tuple[Finding, ...]
    stamp: Stamp
    run_id: int | None
    saved_at: datetime


@dataclass(frozen=True)
class JudgmentTarget:
    kind: TargetKind
    name: str


@dataclass(frozen=True)
class Source:
    kind: SourceKind
    ref: str
    note: str


@dataclass(frozen=True)
class Judgment:
    company: str
    target: JudgmentTarget
    level: JudgmentLevel
    text: str
    sources: tuple[Source, ...]
    status: ItemStatus
    findings: tuple[Finding, ...]
    stamp: Stamp
    run_id: int | None
    saved_at: datetime
    confirmed_at: datetime | None


@dataclass(frozen=True)
class SectionEntry:
    key: str
    title: str
    position: int
    word_limit: int
    renewed_by: RenewedBy


@dataclass(frozen=True)
class JudgmentEntry:
    key: str
    title: str
    position: int
    renewed_by: RenewedBy
    shown_with: str
