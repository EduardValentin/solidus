from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Literal

from solidus.kernel.year_range import YearRange


@dataclass(frozen=True)
class Period:
    start: date | None
    end: date

    @property
    def is_instant(self) -> bool:
        return self.start is None

    @property
    def days(self) -> int | None:
        if self.start is None:
            return None
        return (self.end - self.start).days


@dataclass(frozen=True)
class Company:
    ticker: str
    cik: str
    name: str
    fiscal_year_end: str
    sic: str | None = None


@dataclass(frozen=True)
class CollectedCompany:
    company: Company
    collected_at: datetime


@dataclass(frozen=True)
class KnownCompany:
    company: Company
    favourite: bool
    collected_at: datetime | None
    loaded_at: datetime | None
    refreshed_at: datetime | None


@dataclass(frozen=True)
class ListedCompany:
    ticker: str
    name: str


@dataclass(frozen=True)
class SavedDocument:
    kind: str
    url: str | None
    saved_at: datetime | None


@dataclass(frozen=True)
class CompanyDocument:
    path: str
    text: str
    kind: str | None


@dataclass(frozen=True)
class StoredDocument:
    kind: str
    period_end: date | None
    path: str
    url: str | None = None
    saved_at: datetime | None = None
    accession: str = ""


@dataclass(frozen=True)
class Filing:
    accession: str
    form: str
    filed: date
    period_end: date | None
    primary_document: str
    items: str


@dataclass(frozen=True)
class Fact:
    concept: str
    unit: str
    period: Period
    value: float
    accession: str
    form: str
    filed: date


@dataclass(frozen=True)
class InstanceFact:
    concept: str
    unit: str | None
    period: Period
    value: float
    dimensions: tuple[tuple[str, str], ...]
    decimals: int | None = None


@dataclass(frozen=True)
class PresentationRow:
    role: str
    position: int
    depth: int
    concept: str
    label: str
    negated: bool = False


@dataclass(frozen=True)
class CalculationArc:
    role: str
    parent: str
    child: str
    weight: float


@dataclass(frozen=True)
class FiledRow:
    statement: str
    position: int
    depth: int
    concept: str
    label: str
    is_total: bool
    period: Period
    value: float
    negated: bool = False
    unit: str | None = None

    @property
    def presented_value(self) -> float:
        return -self.value if self.negated else self.value


@dataclass(frozen=True)
class MappingExample:
    line_item: str
    concept: str
    label: str
    unit: str
    negated: bool
    is_total: bool
    from_note: bool = False


@dataclass(frozen=True)
class LineItemMapping:
    line_item: str
    expression: str
    fiscal_year_from: int | None
    fiscal_year_to: int | None
    origin: str
    company_only: bool = True

    @property
    def years(self) -> YearRange:
        return YearRange(self.fiscal_year_from, self.fiscal_year_to)

    @property
    def from_note(self) -> bool:
        return self.origin in ("agent_note", "company_note")

    @property
    def from_company_rule(self) -> bool:
        return self.origin in ("company_rule", "company_note")

    def for_new_year(self, year: int) -> "LineItemMapping":
        return replace(self, fiscal_year_from=year, fiscal_year_to=year,
                       origin="company_note" if self.from_note else "company_rule", company_only=True)

    def overlaps(self, other: "LineItemMapping") -> bool:
        return self.years.overlaps(other.years)

    def without_years_of(self, other: "LineItemMapping") -> list["LineItemMapping"]:
        return [replace(self, fiscal_year_from=r.start, fiscal_year_to=r.end)
                for r in self.years.without(other.years)]


@dataclass(frozen=True)
class NotReportedDeclaration:
    line_item: str
    fiscal_year_from: int | None
    fiscal_year_to: int | None

    def covers(self, fiscal_year: int) -> bool:
        return YearRange(self.fiscal_year_from, self.fiscal_year_to).covers(fiscal_year)


@dataclass(frozen=True)
class LineItemValue:
    line_item: str
    period_type: str
    fiscal_year: int
    fiscal_quarter: int | None
    period_end: date
    value: float | None
    status: str
    expression: str | None
    detail: str


@dataclass(frozen=True)
class CheckResult:
    name: str
    fiscal_year: int | None
    status: str
    detail: str
    summary: str = field(default="", compare=False)


@dataclass(frozen=True)
class InsiderTransaction:
    insider: str
    role: str
    date: date
    code: str
    direction: str
    shares: float
    price: float | None
    open_market: bool
    accession: str = ""
    form: str = ""


@dataclass(frozen=True)
class TextFigure:
    name: str
    period: str
    value: float
    unit: str
    document: str
    passage: str | None
    passage_sha256: str
    source_url: str | None = None
    saved_at: str | None = None


@dataclass(frozen=True)
class PriceQuote:
    as_of: date
    close: float
    source: str


PROJECTION_CASES = ("bull", "base", "bear")
PROJECTED_YEARS = 5


@dataclass(frozen=True)
class Split:
    date: date
    ratio: float


@dataclass(frozen=True)
class StatementRef:
    role: str
    name: str


@dataclass(frozen=True)
class MetricValue:
    metric: str
    period_type: str
    fiscal_year: int
    fiscal_quarter: int | None
    value: float | None
    inputs: tuple[str, ...]
    inputs_not_reported: tuple[str, ...] = ()


@dataclass(frozen=True)
class SegmentFigure:
    concept: str
    concept_label: str
    dimensions: tuple[tuple[str, str, str], ...]
    period: Period
    value: float

    @property
    def member_labels(self) -> tuple[str, ...]:
        return tuple(label for _, _, label in self.dimensions)


@dataclass(frozen=True)
class BreakdownMember:
    name: str
    tags: tuple[str, ...]


BREAKDOWN_NAMES = ("segments", "regions", "products", "channels")


@dataclass(frozen=True)
class Breakdown:
    name: str
    line_item: str
    members: tuple[BreakdownMember, ...]
    fiscal_year_from: int | None
    fiscal_year_to: int | None
    company_only: bool = True

    @property
    def years(self) -> YearRange:
        return YearRange(self.fiscal_year_from, self.fiscal_year_to)

    def overlaps(self, other: "Breakdown") -> bool:
        return self.years.overlaps(other.years)

    def without_years_of(self, other: "Breakdown") -> list["Breakdown"]:
        return [replace(self, fiscal_year_from=r.start, fiscal_year_to=r.end)
                for r in self.years.without(other.years)]


@dataclass(frozen=True)
class BreakdownFigure:
    breakdown: str
    member: str
    position: int
    fiscal_year: int
    period_end: date
    value: float | None
    share_pct: float | None
    growth_pct: float | None


GapOutcome = Literal["reported", "confirmed_zero", "not_separately_disclosed"]


@dataclass(frozen=True)
class GapEvidence:
    line_item: str
    fiscal_year: int
    outcome: GapOutcome
    value: float | None
    accession: str
    latest_accession: str
    document: str
    document_hash: str
    passage: str
    scale_passage: str | None
    number_as_written: str | None = None
    scale: str | None = None

    @property
    def status(self) -> str:
        return "not_disclosed" if self.outcome == "not_separately_disclosed" else "resolved"

    @property
    def detail(self) -> str:
        return f"{self.outcome} from annual report {self.accession}, {self.document}"
