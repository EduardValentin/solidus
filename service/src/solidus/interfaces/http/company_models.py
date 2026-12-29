from pydantic import BaseModel, Field

from solidus.companies.ports.facade import Depth
from solidus.kernel.facade import GapOutcome


class JobAnswer(BaseModel):
    id: int
    kind: str
    company: str | None
    status: str
    progress: str | None
    error: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None


class RevenueYear(BaseModel):
    fiscal_year: int
    value: float | None


class Revenue(BaseModel):
    years: list[RevenueYear]
    last_known: RevenueYear | None
    compared_with: int | None
    growth_pct: float | None


class CompanyEntry(BaseModel):
    ticker: str
    name: str
    favourite: bool
    depth: Depth | None
    loaded_at: str | None
    refreshed_at: str | None
    warning: str | None
    jobs: list[JobAnswer]
    attention: list[str]
    revenue: Revenue | None


class GapEntry(BaseModel):
    label: str
    fiscal_years: list[int]


class GapGroup(BaseModel):
    sentence: str
    entries: list[GapEntry]


class GapCitation(BaseModel):
    label: str
    fiscal_year: int
    outcome: GapOutcome
    value: float | None
    accession: str
    passage: str
    scale_passage: str | None


class Gaps(BaseModel):
    groups: list[GapGroup]
    evidence: list[GapCitation] = Field(default_factory=list)


class CompanyStatus(CompanyEntry):
    gaps: Gaps | None
    waiting: list[str]
    year_end_changes: list[str]
    proposal_refusal: str | None = Field(default_factory=lambda: None)


class SearchMatch(BaseModel):
    ticker: str
    name: str
    loaded: bool


class FavouriteAnswer(BaseModel):
    ticker: str
    favourite: bool


class PeerAnswer(BaseModel):
    ticker: str
    peer: str
    linked: bool
    job: JobAnswer | None = None
