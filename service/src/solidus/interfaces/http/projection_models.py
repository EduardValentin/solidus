from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, WithJsonSchema

from solidus.interfaces.wire.facade import descriptions


class TreeProposal(BaseModel):
    nodes: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_NODES_SCHEMA)] = Field(
        description=descriptions.PROJECTION_NODES)
    base_fiscal_year: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "integer"}, {"type": "null"}]})] = Field(
        default=None, description=descriptions.BASE_FISCAL_YEAR)
    values: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_CASE_VALUES_SCHEMA)] = Field(
        default=None, description=descriptions.PROJECTION_CASE_VALUES)


class ValueChanges(BaseModel):
    values: Annotated[Any, WithJsonSchema(descriptions.PROJECTION_ENTRIES_SCHEMA)] = Field(
        description=descriptions.PROJECTION_ENTRIES)


class ReasoningChanges(BaseModel):
    lens: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]})] = Field(
        default=None, description=descriptions.LENS)
    rationale: Annotated[Any, WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]})] = Field(
        default=None, description=descriptions.RATIONALE)
    basis: Annotated[Any, WithJsonSchema(descriptions.BASIS_SCHEMA)] = Field(
        default=None, description=descriptions.BASIS)


class ReportedAddress(BaseModel):
    source: str
    name: str
    period_type: str


class NodeAnswer(BaseModel):
    name: str
    label: str
    unit: str
    kind: Literal["assumption", "computed"]
    formula: str | None
    inputs: list[str]
    better: str
    reported: ReportedAddress | None
    base_value: float | None
    basis: str | None


class DerivedAnswer(BaseModel):
    name: str
    label: str
    unit: str


class YearAnswer(BaseModel):
    fiscal_year: int
    figures: dict[str, float | None]


class CaseAnswer(BaseModel):
    case: Literal["bull", "base", "bear"]
    valued: bool
    values: dict[str, list[float]]
    years: list[YearAnswer]
    share_price: float | None
    yearly_return_pct: float | None
    dividends_per_share_total: float | None


class ProjectionAnswer(BaseModel):
    company: str
    base_fiscal_year: int
    fiscal_years: list[int]
    state: Literal["proposed", "settled", "changed_since_settled"]
    settled_at: str | None
    changed_at: str
    price: float | None
    price_as_of: str | None
    lens: str | None
    rationale: str | None
    nodes: list[NodeAnswer]
    derived: list[DerivedAnswer]
    base_year: dict[str, float]
    cases: list[CaseAnswer]
    warnings: list[str]


class Tolerance(BaseModel):
    relative_pct: float
    points_for_percent: float


Status = Literal["ahead", "on_track", "behind", "no_data"]


class CompletedYear(BaseModel):
    fiscal_year: int
    assumed: float | None
    reported: float
    status: Status


class YearInProgress(CompletedYear):
    fiscal_quarter: int
    in_progress: Literal[True]


class StatusCounts(BaseModel):
    ahead: int
    on_track: int
    behind: int
    no_data: int


class TrackedAssumption(BaseModel):
    node: str
    label: str
    unit: str
    better: str
    reported: ReportedAddress
    status: Status
    reason: str
    completed: CompletedYear | None
    in_progress: YearInProgress | None


class CaseTracking(BaseModel):
    case: Literal["bull", "base", "bear"]
    counts: StatusCounts
    assumptions: list[TrackedAssumption]


class ProjectionTrackingAnswer(BaseModel):
    company: str
    base_fiscal_year: int
    rule: str
    tolerance: Tolerance
    cases: list[CaseTracking]


class ListedCase(BaseModel):
    case: Literal["bull", "base", "bear"]
    yearly_return_pct: float | None
    share_price: float | None
    counts: StatusCounts


class ListedProjection(BaseModel):
    company: str
    name: str
    base_fiscal_year: int
    state: Literal["proposed", "settled", "changed_since_settled"]
    settled_at: str | None
    cases: list[ListedCase]


class ProjectionListAnswer(BaseModel):
    rule: str
    projections: list[ListedProjection]
    total: int
    more: int
