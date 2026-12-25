from pydantic import BaseModel

from solidus.interfaces.http.run_models import ModelUsageAnswer
from solidus.runs.ports.facade import RunStatus


class UsageRun(BaseModel):
    run_id: int
    kind: str
    work: str
    company: str
    ran_at: str
    finished_at: str | None
    status: RunStatus
    status_label: str
    usage: list[ModelUsageAnswer]
    estimated_usd: float


class UsageTotal(BaseModel):
    runs: int
    usage: list[ModelUsageAnswer]
    estimated_usd: float


class CompanyUsageTotal(UsageTotal):
    company: str


class KindUsageTotal(UsageTotal):
    work: str


class UsageTotals(BaseModel):
    all: UsageTotal
    by_company: list[CompanyUsageTotal]
    by_kind: list[KindUsageTotal]


class UsageReport(BaseModel):
    company: str | None
    runs: list[UsageRun]
    more: bool
    totals: UsageTotals
    estimate_note: str
