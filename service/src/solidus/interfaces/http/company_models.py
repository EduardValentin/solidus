from pydantic import BaseModel, Field

from solidus.companies.ports.facade import Depth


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


class LineItemGap(BaseModel):
    line_item: str
    label: str
    problem: str
    fiscal_years: list[int]


class Gaps(BaseModel):
    line_items: list[LineItemGap]
    breakdowns: list[str]
    sentences: list[str] = Field(default_factory=list)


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
