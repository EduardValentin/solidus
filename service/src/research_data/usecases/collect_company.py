import logging
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from operator import attrgetter

from research_data.aggregate.annual import AnnualFacts, UnknownFiscalYear
from research_data.aggregate.annual_values import AnnualValues
from research_data.aggregate.breakdowns import (
    BREAKDOWN_LINE_ITEMS,
    AnnualReportSegments,
    breakdown_figures,
    reconciliation_failures,
)
from research_data.aggregate.checks import ITEM_AGREEMENT_PREFIX, apply_check_failures, run_checks
from research_data.aggregate.filed_statements import FiledStatements, build_filed_statements
from research_data.aggregate.claims import COVER_STATEMENT, NOT_REPORTED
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
from research_data.domain.line_items import IDENTITIES, REGISTRY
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
    NotReportedDeclaration,
    SegmentFigure,
)
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.fetch.sec_http import SecUnavailable
from research_data.fetch.sec_source import SecSource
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
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.ports import DatabaseBusy, SchemaMismatch
from research_data.usecases.context import ServiceContext

QUARTERLY_REPORT_FORM = "10-Q"
QUARTERS_PER_YEAR = 4
QUARTERS_SHOWN = 8
MINIMUM_QUARTERS_STORED = QUARTERS_SHOWN + QUARTERS_PER_YEAR
SHARES_OUTSTANDING = "shares_outstanding"
FOUND_STATUSES = ("resolved", "computed")
GAP_STATUSES = ("mismatch", "unmapped")
STATUS_SEVERITY = ("mismatch", "unmapped", NOT_REPORTED, "computed", "resolved")
IDENTITY_NAMES = frozenset(identity.name for identity in IDENTITIES)
BREAKDOWN_CHECK_PREFIX = "breakdown:"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LineItemStatus:
    name: str
    status: str
    detail: str


@dataclass(frozen=True)
class Receipt:
    status: str
    company: dict | None
    periods: dict
    line_items: list[LineItemStatus]
    checks: list[CheckResult]
    sources: list[dict]
    reason: str | None
    checks_summary: dict[str, int] = field(default_factory=dict)
    skipped_filings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class _Sources:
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
class _Corrections:
    mappings: Sequence[LineItemMapping] = ()
    declarations: Sequence[NotReportedDeclaration] = ()
    breakdowns: Sequence[Breakdown] = ()


@dataclass(frozen=True)
class _AppliedBreakdowns:
    figures: list[BreakdownFigure]
    failures: dict[str, dict[int, str]]
    checks: list[CheckResult]


@dataclass(frozen=True)
class DerivedCompany:
    company: Company
    filings: list[Filing]
    parsed: dict[str, _ParsedFiling]
    skipped: list[str]
    facts: list[Fact]
    annual: AnnualFacts
    annual_values: AnnualValues
    values: list[LineItemValue]
    metrics: list[MetricValue]
    checks: list[CheckResult]
    breakdown_figures: list[BreakdownFigure]
    breakdown_failures: dict[str, dict[int, str]]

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


def collect_company(context: ServiceContext, *, subject: str, ticker: str) -> Receipt:
    sources = _Sources(context.now)
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _failed(sources, str(error))
    try:
        collection = _derive_or_fail(context, subject, ticker, sources, _Corrections())
        write_derived(context, subject, collection)
    except (CollectionFailed, SchemaMismatch, DatabaseBusy) as failure:
        return _failed(sources, str(failure))
    except Exception as error:
        logger.exception("storing %s failed", ticker)
        return _failed(sources, f"could not store the figures: {type(error).__name__}: {error}")
    return _receipt(collection, sources)


def derive_company(
    context: ServiceContext, *, subject: str, ticker: str, extra_mappings: Sequence[LineItemMapping] = (),
    extra_declarations: Sequence[NotReportedDeclaration] = (), extra_breakdowns: Sequence[Breakdown] = (),
) -> DerivedCompany:
    subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    return _derive_or_fail(context, subject, ticker, _Sources(context.now), _Corrections(
        extra_mappings, extra_declarations, extra_breakdowns))


def write_derived(
    context: ServiceContext, subject: str, derived: DerivedCompany, *, save_mapping: LineItemMapping | None = None,
    save_declaration: NotReportedDeclaration | None = None, save_breakdown: Breakdown | None = None,
) -> None:
    subject = ticker_symbol(subject)
    ticker = derived.company.ticker
    with closing(context.store(subject)) as store:
        with store.transaction():
            if save_mapping is not None:
                store.add_mapping(ticker, save_mapping)
            if save_declaration is not None:
                store.add_declaration(ticker, save_declaration)
            if save_breakdown is not None:
                store.add_breakdown(ticker, save_breakdown)
            _write(store, derived, "subject" if ticker == subject else "peer", context.now())
        store.compact()


def _derive_or_fail(
    context: ServiceContext, subject: str, ticker: str, sources: _Sources, extra: _Corrections,
) -> DerivedCompany:
    try:
        collection = _collect(context, subject, ticker, sources, extra)
    except UnknownTicker as error:
        raise CollectionFailed(f"{ticker} is not a ticker the SEC lists") from error
    except (SecUnavailable, MalformedPayload, SchemaMismatch, DatabaseBusy) as error:
        raise CollectionFailed(str(error)) from error
    except Exception as error:
        logger.exception("collecting %s failed", ticker)
        raise CollectionFailed(f"internal error: {type(error).__name__}: {error}") from error
    if collection is None:
        raise CollectionFailed(f"{ticker} files no annual report on form 10-K")
    return collection


def _failed(sources: _Sources, reason: str) -> Receipt:
    periods = {"annual": [], "quarterly": [], "latest_quarters": [], "latest_period_end": None}
    return Receipt("failed", None, periods, [], [], sources.used, reason)


def _collect(
    context: ServiceContext, subject: str, ticker: str, sources: _Sources, extra: _Corrections,
) -> DerivedCompany | None:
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
    parsed, skipped = _parse_filings(sec, cik, _filings_to_read(annual, facts, filings), sources)
    saved = _saved_corrections(context, subject, ticker)
    corrections = _Corrections(
        _with_extra(saved.mappings, extra.mappings, attrgetter("line_item")),
        [*saved.declarations, *extra.declarations],
        _with_extra(saved.breakdowns, extra.breakdowns, attrgetter("name")),
    )
    return _derive(company, filings, parsed, skipped, facts, annual, corrections, context.years)


def _saved_corrections(context: ServiceContext, subject: str, ticker: str) -> _Corrections:
    if not context.has_database(subject):
        return _Corrections()
    with closing(context.read_store(subject)) as store:
        return _Corrections(store.mappings(ticker), store.declarations(ticker), store.breakdowns(ticker))


def _with_extra[T: (LineItemMapping, Breakdown)](
    saved: Sequence[T], extra: Sequence[T], key: Callable[[T], str],
) -> list[T]:
    kept = list(saved)
    for new in extra:
        kept = [
            remain for old in kept
            for remain in (old.without_years_of(new) if key(old) == key(new) else [old])
        ]
    return [*kept, *extra]


def _filings_to_read(annual: AnnualFacts, facts: Sequence[Fact], filings: Sequence[Filing]) -> dict[str, int]:
    fiscal_year_by_accession = {accession: year for year, accession in annual.annual_report_accessions().items()}
    if not fiscal_year_by_accession:
        return {}
    latest_year = max(fiscal_year_by_accession.values())
    latest_accession = next(a for a, year in fiscal_year_by_accession.items() if year == latest_year)
    latest_filed = min(fact.filed for fact in facts if fact.accession == latest_accession)
    for filing in filings:
        if filing.form == QUARTERLY_REPORT_FORM and filing.filed > latest_filed:
            fiscal_year_by_accession[filing.accession] = latest_year + 1
    return fiscal_year_by_accession


def _parse_filings(
    sec: SecSource, cik: str, fiscal_years: dict[str, int], sources: _Sources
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


def _apply_breakdowns(
    breakdowns: Sequence[Breakdown], reports_by_line_item: dict[str, list[AnnualReportSegments]],
) -> _AppliedBreakdowns:
    figures: list[BreakdownFigure] = []
    failures: dict[str, dict[int, str]] = defaultdict(dict)
    checks: list[CheckResult] = []
    for breakdown in breakdowns:
        reports = [r for r in reports_by_line_item[breakdown.line_item] if breakdown.years.covers(r.fiscal_year)]
        computed = breakdown_figures(breakdown, reports)
        failed = reconciliation_failures(breakdown, computed, reports)
        if failed:
            failures[breakdown.name].update(failed)
        figures.extend(figure for figure in computed if figure.fiscal_year not in failed)
        checks.extend(
            CheckResult(f"{BREAKDOWN_CHECK_PREFIX}{breakdown.name}", report.fiscal_year,
                        "fail" if report.fiscal_year in failed else "pass", failed.get(report.fiscal_year, ""))
            for report in reports
        )
    return _AppliedBreakdowns(figures, dict(failures), checks)


def _derive(
    company: Company,
    filings: Sequence[Filing],
    parsed: dict[str, _ParsedFiling],
    skipped: list[str],
    facts: Sequence[Fact],
    annual: AnnualFacts,
    corrections: _Corrections,
    years: int,
) -> DerivedCompany:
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
        quarters=max(QUARTERS_PER_YEAR * years, MINIMUM_QUARTERS_STORED))
    trailing = trailing_twelve_months(quarters, values)
    absences = quarterly_absences(
        values, quarters, facts=facts, mappings=stored_mappings,
        quarterly_reports=[filing.statements for filing in parsed.values() if filing.fiscal_year > latest_year])
    all_values = [*values, *with_absences([*quarters, *trailing], absences)]
    base_metrics = compute_metrics(all_values)
    breakdowns = _apply_breakdowns(corrections.breakdowns, {
        line_item: _segment_reports(annual, parsed, values, line_item) for line_item in BREAKDOWN_LINE_ITEMS})
    return DerivedCompany(
        company=company,
        filings=[filing for filing in filings if filing.accession in parsed or filing.accession in skipped],
        parsed=parsed,
        skipped=skipped,
        facts=list(facts),
        annual=annual,
        annual_values=annual_values,
        values=all_values,
        metrics=[*base_metrics, *growth_metrics(all_values, base_metrics)],
        checks=[*checks, *breakdowns.checks],
        breakdown_figures=breakdowns.figures,
        breakdown_failures=breakdowns.failures,
    )


def _write(store: SqliteStore, collection: DerivedCompany, role: str, collected_at: datetime) -> None:
    ticker = collection.company.ticker
    with store.transaction():
        store.upsert_company(collection.company, role, collected_at)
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


def _line_item_statuses(annual_values: Sequence[LineItemValue]) -> list[LineItemStatus]:
    by_item: dict[str, list[LineItemValue]] = defaultdict(list)
    for value in annual_values:
        by_item[value.line_item].append(value)
    order = list(REGISTRY)
    statuses = []
    for name in sorted(by_item, key=order.index):
        worst = min((value.status for value in by_item[name]), key=STATUS_SEVERITY.index)
        years = sorted(value.fiscal_year for value in by_item[name] if value.status == worst)
        statuses.append(LineItemStatus(name, worst, _status_detail(worst, years)))
    return statuses


def _status_detail(status: str, years: Sequence[int]) -> str:
    listed = ", ".join(map(str, years))
    if status in GAP_STATUSES:
        return f"{status} in {listed}"
    if status == NOT_REPORTED:
        return f"not reported in {listed}"
    return ""


def _figure_free(check: CheckResult) -> CheckResult:
    if check.status != "fail":
        return check
    if check.name.startswith(ITEM_AGREEMENT_PREFIX):
        names = [part.partition(": stored ")[0] for part in check.detail.split("; ")]
        verb = "disagrees" if len(names) == 1 else "disagree"
        return replace(check, detail=f"{', '.join(names)} {verb} with the filed statement")
    if check.name in IDENTITY_NAMES:
        return replace(check, detail="does not add up")
    if check.name.startswith(BREAKDOWN_CHECK_PREFIX):
        return replace(check, detail="the members no longer add up to revenue")
    return check


def _receipt(collection: DerivedCompany, sources: _Sources) -> Receipt:
    company = collection.company
    annual_values = [v for v in collection.values if v.period_type == "FY"]
    quarter_labels = sorted({(v.fiscal_year, v.fiscal_quarter) for v in collection.values if v.period_type == "Q"})
    latest_year = collection.annual.fiscal_years[-1]
    line_items = _line_item_statuses(annual_values)
    checks = collection.checks
    has_gaps = (
        any(line.status in GAP_STATUSES for line in line_items)
        or any(check.status == "fail" for check in checks)
        or bool(collection.skipped)
    )
    quarterly = [f"FY{year}Q{quarter}" for year, quarter in quarter_labels]
    return Receipt(
        status="complete_with_gaps" if has_gaps else "complete",
        company={"ticker": company.ticker, "name": company.name, "sec_identifier": company.cik,
                 "fiscal_year_end": company.fiscal_year_end},
        periods={
            "annual": list(collection.annual.fiscal_years),
            "quarterly": quarterly,
            "latest_quarters": quarterly[-QUARTERS_SHOWN:],
            "latest_period_end": max(v.period_end for v in collection.values).isoformat(),
        },
        line_items=line_items,
        checks=[_figure_free(c) for c in checks if c.fiscal_year == latest_year or c.status == "fail"],
        sources=sources.used,
        reason=None,
        checks_summary=dict(Counter(check.status for check in checks)),
        skipped_filings=list(collection.skipped),
    )
