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
    nodes: list[NodeAnswer]
    derived: list[DerivedAnswer]
    base_year: dict[str, float]
    cases: list[CaseAnswer]
    warnings: list[str]
