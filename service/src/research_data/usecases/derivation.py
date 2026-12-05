import logging
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from operator import attrgetter

from research_data.aggregate.annual import AnnualFacts, UnknownFiscalYear, filings_to_read
from research_data.aggregate.annual_values import AnnualValues
from research_data.aggregate.breakdowns import (
    BREAKDOWN_LINE_ITEMS,
    AnnualReportSegments,
    apply_breakdowns,
)
from research_data.aggregate.corrections import Corrections, with_extra
from research_data.aggregate.checks import apply_check_failures, run_checks
from research_data.aggregate.filed_statements import FiledStatements, build_filed_statements
from research_data.aggregate.claims import COVER_STATEMENT
from research_data.aggregate.mapping import resolve
from research_data.aggregate.growth import growth_metrics
from research_data.aggregate.metrics import compute_metrics
from research_data.aggregate.not_reported import (
    apply_declarations,
    mark_balance_sheet_absences,
    quarterly_absences,
    with_absences,
    with_unsourced_balance_sheet_lines,
)
from research_data.aggregate.quarterly import quarterly_values, trailing_twelve_months
from research_data.aggregate.segments import segment_figures
from research_data.aggregate.shares import cover_page_shares, split_adjusted
from research_data.domain.errors import MalformedPayload
from research_data.domain.expressions import concepts
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    CheckResult,
    Company,
    Fact,
    Filing,
    LineItemMapping,
    LineItemValue,
    MetricValue,
    SegmentFigure,
)
from research_data.domain.tickers import ticker_symbol
from research_data.parse.filing_index import NoStructuredData, locate_files, parse_summary
from research_data.parse.sec_json import (
    UnknownTicker,
    find_company,
    older_pages,
    parse_company,
    parse_company_facts,
    parse_filings,
    parse_reported_fiscal_years,
)
from research_data.parse.xbrl_instance import parse_instance
from research_data.parse.xbrl_linkbases import parse_calculation, parse_label_roles, parse_labels, parse_presentation
from research_data.usecases.errors import DatabaseBusy
from research_data.usecases.ports import SecSource, SecUnavailable, Store
from research_data.usecases.context import ServiceContext

QUARTERS_PER_YEAR = 4
QUARTERS_SHOWN = 8
MINIMUM_QUARTERS_STORED = QUARTERS_SHOWN + QUARTERS_PER_YEAR
SHARES_OUTSTANDING = "shares_outstanding"
FOUND_STATUSES = ("resolved", "computed")
logger = logging.getLogger(__name__)


class Sources:
    def __init__(self, now: Callable[[], datetime]) -> None:
        self._now = now
        self.used: list[dict] = []

    def add(self, endpoint: str) -> None:
        self.used.append({"endpoint": endpoint, "retrieved_at": self._now().isoformat()})


@dataclass(frozen=True)
class _ParsedFiling:
    fiscal_year: int
    statements: FiledStatements
    segments: list[SegmentFigure]


class CollectionFailed(Exception):
    pass


@dataclass(frozen=True)
class _FetchedCompany:
    company: Company
    filings: list[Filing]
    parsed: dict[str, _ParsedFiling]
    skipped: list[str]
    facts: list[Fact]
    annual: AnnualFacts
    years: int


@dataclass(frozen=True)
class DerivedCompany:
    fetched: _FetchedCompany
    annual_values: AnnualValues
    values: list[LineItemValue]
    metrics: list[MetricValue]
    checks: list[CheckResult]
    breakdown_figures: list[BreakdownFigure]
    breakdown_failures: dict[str, dict[int, str]]
    saved: Corrections
    extra: Corrections

    @property
    def company(self) -> Company:
        return self.fetched.company

    @property
    def filings(self) -> list[Filing]:
        return [
            filing for filing in self.fetched.filings
            if filing.accession in self.parsed or filing.accession in self.skipped
        ]

    @property
    def parsed(self) -> dict[str, _ParsedFiling]:
        return self.fetched.parsed

    @property
    def skipped(self) -> list[str]:
        return self.fetched.skipped

    @property
    def facts(self) -> list[Fact]:
        return self.fetched.facts

    @property
    def annual(self) -> AnnualFacts:
        return self.fetched.annual

    @property
    def filed_by_year(self) -> dict[int, FiledStatements]:
        return _annual_statements(self.annual, self.parsed)

    def segment_reports(self, line_item: str) -> list[AnnualReportSegments]:
        return _segment_reports(self.annual, self.parsed, self.values, line_item)

    @property
    def stored_facts(self) -> list[Fact]:
        used = {
            concept for value in self.values
            if value.status in FOUND_STATUSES and value.expression
            for concept in concepts(value.expression)
        }
        return [fact for fact in self.facts if fact.concept in used]


Refusal = Callable[[DerivedCompany], list[str]]


class WriteRefused(Exception):
    def __init__(self, reasons: list[str], derived: DerivedCompany) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons
        self.derived = derived


def derive_company(context: ServiceContext, *, ticker: str, extra: Corrections = Corrections()) -> DerivedCompany:
    return derive_or_fail(context, ticker_symbol(ticker), Sources(context.now), extra)


def write_derived(
    context: ServiceContext, derived: DerivedCompany, *, save: Corrections = Corrections(),
    refusal: Refusal | None = None,
) -> DerivedCompany:
    ticker = derived.company.ticker
    with closing(context.store()) as store, store.transaction():
        store.lock_company(ticker)
        saved = Corrections(store.mappings(ticker), store.declarations(ticker), store.breakdowns(ticker))
        stored = derived if _same_corrections(saved, derived.saved) else _derived_again(derived, saved)
        if stored is not derived and refusal is not None:
            reasons = refusal(stored)
            if reasons:
                raise WriteRefused(reasons, stored)
        for mapping in save.mappings:
            save_mapping(store, ticker, mapping)
        for declaration in save.declarations:
            store.add_declaration(ticker, declaration)
        for breakdown in save.breakdowns:
            save_breakdown(store, ticker, breakdown)
        _write(store, stored, context.now())
    return stored


def _same_corrections(saved: Corrections, other: Corrections) -> bool:
    return (list(saved.mappings), list(saved.declarations), list(saved.breakdowns)) == (
        list(other.mappings), list(other.declarations), list(other.breakdowns))


def _derived_again(derived: DerivedCompany, saved: Corrections) -> DerivedCompany:
    return _derive(derived.fetched, saved, derived.extra)


def save_mapping(store: Store, ticker: str, mapping: LineItemMapping) -> None:
    merged = with_extra(store.mappings(ticker), [mapping], attrgetter("line_item"))
    store.replace_mappings(ticker, mapping.line_item, [each for each in merged if each.line_item == mapping.line_item])


def save_breakdown(store: Store, ticker: str, breakdown: Breakdown) -> None:
    merged = with_extra(store.breakdowns(ticker), [breakdown], attrgetter("name"))
    store.replace_breakdowns(ticker, breakdown.name, [each for each in merged if each.name == breakdown.name])


def derive_or_fail(context: ServiceContext, ticker: str, sources: Sources, extra: Corrections) -> DerivedCompany:
    try:
        collection = _collect(context, ticker, sources, extra)
    except UnknownTicker as error:
        raise CollectionFailed(f"{ticker} is not a ticker the SEC lists") from error
    except (SecUnavailable, MalformedPayload, DatabaseBusy) as error:
        raise CollectionFailed(str(error)) from error
    except Exception as error:
        logger.exception("collecting %s failed", ticker)
        raise CollectionFailed(f"internal error: {type(error).__name__}: {error}") from error
    if collection is None:
        raise CollectionFailed(f"{ticker} files no annual report on form 10-K")
    return collection


def _collect(context: ServiceContext, ticker: str, sources: Sources, extra: Corrections) -> DerivedCompany | None:
    sec = context.sec
    cik, _ = find_company(sec.company_tickers(), ticker)
    sources.add("ticker list")
    submissions = sec.submissions(cik)
    sources.add("submissions")
    company = parse_company(submissions, ticker)
    filings = parse_filings(submissions)
    company_facts = sec.company_facts(cik)
    facts = parse_company_facts(company_facts)
    sources.add("company facts")
    annual = AnnualFacts(facts, context.years, parse_reported_fiscal_years(company_facts))
    if not annual.fiscal_years:
        return None

    for page in older_pages(submissions, annual.period_end(annual.fiscal_years[0])):
        filings.extend(parse_filings(sec.submissions_page(page)))
        sources.add(f"submissions page {page}")
    parsed, skipped = _parse_filings(sec, cik, filings_to_read(annual, facts, filings), sources)
    fetched = _FetchedCompany(company, filings, parsed, skipped, list(facts), annual, context.years)
    return _derive(fetched, _saved_corrections(context, ticker), extra)


def _saved_corrections(context: ServiceContext, ticker: str) -> Corrections:
    with closing(context.read_store()) as store:
        return Corrections(store.mappings(ticker), store.declarations(ticker), store.breakdowns(ticker))


def _combined(saved: Corrections, extra: Corrections) -> Corrections:
    return Corrections(
        with_extra(saved.mappings, extra.mappings, attrgetter("line_item")),
        [*saved.declarations, *extra.declarations],
        with_extra(saved.breakdowns, extra.breakdowns, attrgetter("name")),
    )


def _parse_filings(
    sec: SecSource, cik: str, fiscal_years: dict[str, int], sources: Sources
) -> tuple[dict[str, _ParsedFiling], list[str]]:
    parsed: dict[str, _ParsedFiling] = {}
    skipped: list[str] = []
    for accession, fiscal_year in fiscal_years.items():
        index = sec.filing_index(cik, accession)
        sources.add(f"filing {accession}")
        try:
            parsed[accession] = _parse_filing(sec, cik, accession, index, fiscal_year)
        except NoStructuredData:
            skipped.append(accession)
    return parsed, skipped


def _parse_filing(sec: SecSource, cik: str, accession: str, index: dict, fiscal_year: int) -> _ParsedFiling:
    names = locate_files(index)

    def read(name: str) -> bytes:
        return sec.filing_file(cik, accession, name)

    label_xml = read(names.labels)
    labels = parse_labels(label_xml)
    presentation = parse_presentation(read(names.presentation), labels, parse_label_roles(label_xml))
    if not labels or not presentation:
        raise NoStructuredData("the filing's linkbases hold no labels or no presentation")
    instance = parse_instance(read(names.instance))
    statements = build_filed_statements(
        statements=parse_summary(read(names.summary)),
        presentation=presentation,
        calculation=parse_calculation(read(names.calculation)) if names.calculation else [],
        facts=instance,
    )
    return _ParsedFiling(fiscal_year, statements, segment_figures(instance, labels))


def _annual_statements(annual: AnnualFacts, parsed: dict[str, _ParsedFiling]) -> dict[int, FiledStatements]:
    accessions = annual.annual_report_accessions()
    return {year: parsed[accession].statements for year, accession in accessions.items() if accession in parsed}


def _prior_period_end(annual: AnnualFacts, fiscal_year: int) -> date | None:
    try:
        return annual.period_end(fiscal_year - 1)
    except UnknownFiscalYear:
        return None


def _segment_reports(
    annual: AnnualFacts, parsed: dict[str, _ParsedFiling], values: Sequence[LineItemValue], line_item: str,
) -> list[AnnualReportSegments]:
    found = {
        v.fiscal_year: v for v in values
        if v.period_type == "FY" and v.line_item == line_item and v.status in FOUND_STATUSES
    }
    reports = []
    for year, accession in annual.annual_report_accessions().items():
        if accession not in parsed:
            continue
        line = found.get(year)
        reports.append(AnnualReportSegments(
            fiscal_year=year,
            period_end=annual.period_end(year),
            prior_period_end=_prior_period_end(annual, year),
            total=None if line is None else line.value,
            concepts=frozenset(concepts(line.expression)) if line is not None and line.expression else frozenset(),
            figures=parsed[accession].segments,
        ))
    return reports


def _derive(fetched: _FetchedCompany, saved: Corrections, extra: Corrections) -> DerivedCompany:
    annual, parsed, facts = fetched.annual, fetched.parsed, fetched.facts
    corrections = _combined(saved, extra)
    stored_mappings = corrections.mappings
    filed = _annual_statements(annual, parsed)
    annual_values = AnnualValues(annual, filed)
    values = resolve(annual_values=annual_values, stored=stored_mappings)
    checks = run_checks(values=values, annual_values=annual_values)
    values = apply_check_failures(values, checks)
    values = mark_balance_sheet_absences(values, checks, filed)
    values = with_unsourced_balance_sheet_lines(values, checks)
    values = apply_declarations(values, corrections.declarations, filed, annual, stored_mappings)
    values = [v for v in values if v.line_item != SHARES_OUTSTANDING] + cover_page_shares(facts, annual)
    values = split_adjusted(values, facts, annual.reference)

    latest_year = annual.fiscal_years[-1]
    expressions_by_item = {
        v.line_item: v.expression for v in values
        if v.fiscal_year == latest_year and v.status in FOUND_STATUSES
        and REGISTRY[v.line_item].statement != COVER_STATEMENT
    }
    quarters = quarterly_values(
        facts=facts, expressions_by_item=expressions_by_item, reference=annual.reference,
        quarters=max(QUARTERS_PER_YEAR * fetched.years, MINIMUM_QUARTERS_STORED))
    trailing = trailing_twelve_months(quarters, values)
    absences = quarterly_absences(
        values, quarters, facts=facts, mappings=stored_mappings,
        quarterly_reports=[filing.statements for filing in parsed.values() if filing.fiscal_year > latest_year])
    all_values = [*values, *with_absences([*quarters, *trailing], absences)]
    base_metrics = compute_metrics(all_values)
    breakdowns = apply_breakdowns(corrections.breakdowns, {
        line_item: _segment_reports(annual, parsed, values, line_item) for line_item in BREAKDOWN_LINE_ITEMS})
    return DerivedCompany(
        fetched=fetched,
        annual_values=annual_values,
        values=all_values,
        metrics=[*base_metrics, *growth_metrics(all_values, base_metrics)],
        checks=[*checks, *breakdowns.checks],
        breakdown_figures=breakdowns.figures,
        breakdown_failures=breakdowns.failures,
        saved=saved,
        extra=extra,
    )


def _write(store: Store, collection: DerivedCompany, collected_at: datetime) -> None:
    ticker = collection.company.ticker
    with store.transaction():
        store.upsert_company(collection.company, collected_at)
        store.replace_filings(ticker, collection.filings)
        store.replace_facts(ticker, collection.stored_facts)
        store.prune_filed(ticker, collection.parsed.keys())
        for accession, filing in collection.parsed.items():
            rows = [row for statement_rows in filing.statements.rows.values() for row in statement_rows]
            store.replace_filed_rows(ticker, filing.fiscal_year, accession, rows)
            store.replace_segments(ticker, accession, filing.segments)
            store.replace_calculation_parents(ticker, accession, filing.statements.parents)
        store.replace_values(ticker, collection.values)
        store.replace_metrics(ticker, collection.metrics)
        store.replace_checks(ticker, collection.checks)
        store.replace_breakdown_figures(ticker, collection.breakdown_figures)
