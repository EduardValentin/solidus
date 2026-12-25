from pydantic import BaseModel, Field

from solidus.interfaces.wire.facade import descriptions


class KpiDefine(BaseModel):
    label: str = Field(description=descriptions.KPI_LABEL)
    meaning: str = Field(description=descriptions.KPI_MEANING)
    unit: str = Field(description=descriptions.KPI_UNIT)
    period_type: str = Field(description=descriptions.KPI_PERIOD_TYPE)
    where_reported: str = Field(description=descriptions.KPI_WHERE_REPORTED)


class KpiValueRecord(BaseModel):
    period: str = Field(description=descriptions.KPI_PERIOD)
    number_as_written: str = Field(description=descriptions.KPI_NUMBER)
    scale: str = Field(description=descriptions.KPI_SCALE)
    document: str = Field(description=descriptions.KPI_DOCUMENT)
    passage: str = Field(description=descriptions.KPI_PASSAGE)
    scale_passage: str | None = Field(default=None, description=descriptions.KPI_SCALE_PASSAGE)


class KpiDefinitionAnswer(BaseModel):
    company: str
    name: str
    label: str
    meaning: str
    unit: str
    period_type: str
    where_reported: str


class RecordedKpiValue(BaseModel):
    stored: bool
    period: str
    value: float
    origin: str


class LatestKpiValue(BaseModel):
    period: str
    value: float
    origin: str


class ListedKpi(KpiDefinitionAnswer):
    values: int
    latest: LatestKpiValue | None
    waiting_period: str | None


class KpiList(BaseModel):
    kpis: list[ListedKpi]
    more: int


class ReadKpiValue(BaseModel):
    name: str
    period: str
    value: float
    document: str


class UnreadKpi(BaseModel):
    name: str
    period: str
    reason: str


class KpisReadByRule(BaseModel):
    company: str
    read: list[ReadKpiValue]
    not_read: list[UnreadKpi]
