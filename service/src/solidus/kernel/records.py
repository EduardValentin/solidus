from dataclasses import dataclass, field, fields, replace
from datetime import date, datetime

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


@dataclass(frozen=True)
class LineItemMapping:
    line_item: str
    expression: str
    fiscal_year_from: int | None
    fiscal_year_to: int | None
    origin: str

    @property
    def years(self) -> YearRange:
        return YearRange(self.fiscal_year_from, self.fiscal_year_to)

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
PROJECTION_STAGES = ("proposed", "settled")
PROJECTED_YEARS = 5


@dataclass(frozen=True)
class ProjectionAssumptions:
    revenue_growth_pct_year1: float
    revenue_growth_pct_year5: float
    net_margin_pct_year1: float
    net_margin_pct_year5: float
    fcf_margin_pct_year1: float
    fcf_margin_pct_year5: float
    share_count_change_pct: float
    dividend_per_share_year1: float
    dividend_growth_pct: float
    pe_year5: float


ASSUMPTION_NAMES = tuple(assumption.name for assumption in fields(ProjectionAssumptions))


@dataclass(frozen=True)
class ProjectionYear:
    fiscal_year: int
    revenue: float
    diluted_shares: float
    revenue_growth_pct: float | None
    net_margin_pct: float | None
    net_income: float | None
    fcf_margin_pct: float | None
    fcf: float | None
    eps: float | None
    dividend_per_share: float | None


@dataclass(frozen=True)
class ProjectionBase:
    year: ProjectionYear
    price: float
    price_as_of: date


@dataclass(frozen=True)
class ProjectionCase:
    case: str
    stage: str
    assumptions: ProjectionAssumptions
    base: ProjectionBase
    years: tuple[ProjectionYear, ...]
    dividends_per_share_total: float
    share_price_year5: float | None
    yearly_return_pct: float | None
    computed_at: datetime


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
