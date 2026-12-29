from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import date, datetime
from operator import attrgetter

from solidus.collection.usecases.corrections import Corrections, SavedRules, SharedExamples, with_extra
from solidus.figures.facade import (
    AnnualFacts,
    AnnualReportSegments,
    AnnualValues,
    apply_breakdowns,
    apply_check_failures,
    apply_declarations,
    apply_examples,
    apply_gap_evidence,
    BREAKDOWN_LINE_ITEMS,
    build_filed_statements,
    compute_metrics,
    cover_page_shares,
    FiledStatements,
    filings_to_read,
    growth_metrics,
    mark_balance_sheet_absences,
    quarterly_absences,
    quarterly_values,
    resolve_sources,
    run_checks,
    segment_figures,
    split_adjusted,
    supplement_statements,
    trailing_twelve_months,
    with_absences,
    with_unsourced_balance_sheet_lines,
)
from solidus.kernel.facade import (
    Breakdown,
    BreakdownFigure,
    BREAKDOWN_NAMES,
    CheckResult,
    Company,
    concepts,
    Fact,
    Filing,
    GapEvidence,
    LineItemMapping,
    LineItemValue,
    MalformedPayload,
    MetricValue,
    SegmentFigure,
    ticker_symbol,
)
from solidus.collection.ports.facade import (
    DatabaseBusy,
    NoStructuredData,
    SecParsing,
    SecSource,
    SecUnavailable,
    Store,
    StoreReader,
    UnknownTicker,
)
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.gap_documents import current_evidence

QUARTERS_PER_YEAR = 4
QUARTERS_SHOWN = 8
MINIMUM_QUARTERS_STORED = QUARTERS_SHOWN + QUARTERS_PER_YEAR
SHARES_OUTSTANDING = "shares_outstanding"
FOUND_STATUSES = ("resolved", "computed")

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
    applied_evidence: tuple[GapEvidence, ...]
    saved: SavedRules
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

    def latest_revenue_report(self) -> AnnualReportSegments | None:
        year = self.annual.fiscal_years[-1]
        statement = self.filed_by_year.get(year)
        report = next((r for r in self.segment_reports("revenue") if r.fiscal_year == year), None)
        if statement and report and report.has_filed_total(statement.rows.get("income", [])):
            return report
        return None

    @property
    def stored_facts(self) -> list[Fact]:
        used = {
            concept for value in self.values
            if value.status in FOUND_STATUSES and value.expression
            for concept in concepts(value.expression)
        }
        if "us-gaap:LongTermDebtCurrent" in used:
            used.add("us-gaap:LongTermDebt")
        return [fact for fact in self.facts if fact.concept in used]


Refusal = Callable[[DerivedCompany], list[str]]


class WriteRefused(Exception):
    def __init__(self, reasons: list[str], derived: DerivedCompany) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = reasons
        self.derived = derived


def derive_company(context: ServiceContext, *, ticker: str, extra: Corrections = Corrections()) -> DerivedCompany:
    return derive_or_fail(context, ticker_symbol(ticker), Sources(context.now), extra)


def with_mappings(derived: DerivedCompany, mappings: Sequence[LineItemMapping]) -> DerivedCompany:
    return _derive(derived.fetched, derived.saved, replace(derived.extra, mappings=mappings))


def with_breakdowns(derived: DerivedCompany, breakdowns: Sequence[Breakdown]) -> DerivedCompany:
    return _derive(derived.fetched, derived.saved, replace(derived.extra, breakdowns=breakdowns))


def _corrections(context: ServiceContext, store: StoreReader, company: Company) -> SavedRules:
    ticker = company.ticker
    known = store.known_company(ticker)
    if known and known.company.cik != company.cik:
        raise CollectionFailed(f"{ticker} now identifies a different SEC issuer. Its saved data and rules were kept.")
    local = Corrections(
        mappings=tuple(store.mappings(ticker)),
        declarations=tuple(store.declarations(ticker)),
        breakdowns=tuple(store.breakdowns(ticker)),
        evidence=current_evidence(context, store, ticker, store.gap_evidence(ticker)),
    )
    shared = SharedExamples(
        mappings=frozenset(store.mapping_examples(ticker)),
        breakdowns=frozenset(store.breakdown_examples(ticker)),
    )
    return SavedRules(local, shared)


def write_derived(
    context: ServiceContext, derived: DerivedCompany, *, save: Corrections = Corrections(),
    refusal: Refusal | None = None,
) -> DerivedCompany:
    ticker = derived.company.ticker
    with closing(context.store()) as store, store.transaction():
        store.lock_company(ticker)
        saved = _corrections(context, store, derived.company)
        stored = derived if saved == derived.saved else _derive(derived.fetched, saved, derived.extra)
        if stored is not derived and refusal is not None:
            reasons = refusal(stored)
            if reasons:
                raise WriteRefused(reasons, stored)
        if save.evidence:
            if current_evidence(context, store, ticker, list(save.evidence)) != save.evidence:
                raise WriteRefused(["the cited document changed during collection"], stored)
            for evidence in save.evidence:
                store.save_gap_evidence(ticker, evidence)
        for mapping in save.mappings:
            save_mapping(store, ticker, mapping)
        for declaration in save.declarations:
            store.add_declaration(ticker, declaration)
        for breakdown in save.breakdowns:
            save_breakdown(store, ticker, breakdown)
        _write(store, stored, context.now())
    return stored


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
        context.diagnostics.exception("collecting %s failed", ticker)
        raise CollectionFailed(f"internal error: {type(error).__name__}: {error}") from error
    if collection is None:
        raise CollectionFailed(f"{ticker} files no annual report on form 10-K")
    return collection


def _collect(context: ServiceContext, ticker: str, sources: Sources, extra: Corrections) -> DerivedCompany | None:
    sec = context.sec
    parser = context.parser
    cik, _ = parser.find_company(sec.company_tickers(), ticker)
    sources.add("ticker list")
    submissions = sec.submissions(cik)
    sources.add("submissions")
    company = parser.parse_company(submissions, ticker)
    filings = parser.parse_filings(submissions)
    company_facts = sec.company_facts(cik)
    facts = parser.parse_company_facts(company_facts)
    sources.add("company facts")
    annual = AnnualFacts(facts, context.years, parser.parse_reported_fiscal_years(company_facts))
    if not annual.fiscal_years:
        return None

    for page in parser.older_pages(submissions, annual.period_end(annual.fiscal_years[0])):
        filings.extend(parser.parse_filings(sec.submissions_page(page)))
        sources.add(f"submissions page {page}")
    parsed, skipped = _parse_filings(sec, parser, cik, filings_to_read(annual, facts, filings), sources)
    fetched = _FetchedCompany(company, filings, parsed, skipped, list(facts), annual, context.years)
    return _derive(fetched, _saved_corrections(context, company), extra)


def _saved_corrections(context: ServiceContext, company: Company) -> SavedRules:
    with closing(context.read_store()) as store:
        return _corrections(context, store, company)


def _combined(saved: Corrections, extra: Corrections) -> Corrections:
    return Corrections(
        with_extra(saved.mappings, extra.mappings, attrgetter("line_item")),
        [*saved.declarations, *extra.declarations],
        with_extra(saved.breakdowns, extra.breakdowns, attrgetter("name")),
        evidence=(*saved.evidence, *extra.evidence),
    )


def _parse_filings(
    sec: SecSource, parser: SecParsing, cik: str, fiscal_years: dict[str, int], sources: Sources
) -> tuple[dict[str, _ParsedFiling], list[str]]:
    parsed: dict[str, _ParsedFiling] = {}
    skipped: list[str] = []
    for accession, fiscal_year in fiscal_years.items():
        index = sec.filing_index(cik, accession)
        sources.add(f"filing {accession}")
        try:
            parsed[accession] = _parse_filing(sec, parser, cik, accession, index, fiscal_year)
        except NoStructuredData:
            skipped.append(accession)
    return parsed, skipped


def _parse_filing(
    sec: SecSource, parser: SecParsing, cik: str, accession: str, index: dict, fiscal_year: int
) -> _ParsedFiling:
    names = parser.locate_files(index)

    def read(name: str) -> bytes:
        return sec.filing_file(cik, accession, name)

    label_xml = read(names.labels)
    labels = parser.parse_labels(label_xml)
    presentation = parser.parse_presentation(read(names.presentation), labels, parser.parse_label_roles(label_xml))
    if not labels or not presentation:
        raise NoStructuredData("the filing's linkbases hold no labels or no presentation")
    instance = parser.parse_instance(read(names.instance))
    summary = read(names.summary)
    statements = build_filed_statements(
        statements=parser.parse_summary(summary),
        notes=parser.parse_summary(summary, "Details"),
        presentation=presentation,
        calculation=parser.parse_calculation(read(names.calculation)) if names.calculation else [],
        facts=instance,
    )
    if names.inline and (qualified := statements.qualified_rows()):
        try:
            captions = parser.inline_labels(read(names.inline), {r.concept for r in qualified})
        except (SecUnavailable, MalformedPayload):
            captions = {}
        statements = statements.with_inline_labels(captions)
    return _ParsedFiling(fiscal_year, statements, segment_figures(instance, labels))


def _annual_statements(annual: AnnualFacts, parsed: dict[str, _ParsedFiling]) -> dict[int, FiledStatements]:
    accessions = annual.annual_report_accessions()
    return {year: parsed[accession].statements for year, accession in accessions.items() if accession in parsed}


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
            prior_period_end=None if (before := annual.year_before(year)) is None else annual.period_end(before),
            total=None if line is None else line.value,
            concepts=frozenset(concepts(line.expression)) if line is not None and line.expression else frozenset(),
            figures=parsed[accession].segments,
        ))
    return reports


def _derive(fetched: _FetchedCompany, saved: SavedRules, extra: Corrections) -> DerivedCompany:
    annual, parsed, facts = fetched.annual, fetched.parsed, fetched.facts
    corrections = _combined(saved.company, extra)
    stored_mappings = corrections.mappings
    filed = _annual_statements(annual, parsed)
    annual_values = AnnualValues(annual, filed)
    direct = resolve_sources(annual_values=annual_values, stored=stored_mappings)
    values = apply_examples(direct.values, annual_values, saved.shared.mappings)
    checks = run_checks(values=values, annual_values=annual_values)
    values = apply_check_failures(values, checks)
    values = supplement_statements(values, annual_values)
    values = mark_balance_sheet_absences(values, checks, filed)
    values = with_unsourced_balance_sheet_lines(values, checks)
    values = apply_declarations(values, corrections.declarations, filed, annual, stored_mappings)
    values = [v for v in values if v.line_item != SHARES_OUTSTANDING] + cover_page_shares(facts, annual)
    evidence = apply_gap_evidence(values, annual_values, corrections.evidence, checks)
    values = split_adjusted(evidence.values, facts, annual.reference)

    latest_year = annual.fiscal_years[-1]
    expressions_by_item = {
        v.line_item: direct.quarterly[v.line_item] for v in values
        if v.fiscal_year == latest_year and v.status in FOUND_STATUSES and v.line_item in direct.quarterly
    }
    quarters = quarterly_values(
        facts=facts, expressions_by_item=expressions_by_item, reference=annual.reference,
        quarters=max(QUARTERS_PER_YEAR * fetched.years, MINIMUM_QUARTERS_STORED))
    trailing = trailing_twelve_months(quarters, values, facts)
    absences = quarterly_absences(
        values, quarters, facts=facts, mappings=stored_mappings,
        quarterly_reports=[filing.statements for filing in parsed.values() if filing.fiscal_year > latest_year])
    all_values = [*values, *with_absences([*quarters, *trailing], absences)]
    base_metrics = compute_metrics(all_values)
    splits = [b for b in corrections.breakdowns if len(b.members) >= 2]
    breakdowns = apply_breakdowns(splits, {
        line_item: _segment_reports(annual, parsed, values, line_item) for line_item in BREAKDOWN_LINE_ITEMS})
    return DerivedCompany(
        fetched=fetched,
        annual_values=annual_values,
        values=all_values,
        metrics=[*base_metrics, *growth_metrics(all_values, base_metrics)],
        checks=[*evidence.checks, *breakdowns.checks],
        applied_evidence=evidence.applied,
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
            rows.extend(n.row for n in filing.statements.notes)
            store.replace_filed_rows(ticker, filing.fiscal_year, accession, rows)
            store.replace_segments(ticker, accession, filing.segments)
            store.replace_calculation_parents(ticker, accession, filing.statements.parents)
        store.replace_values(ticker, collection.values)
        store.replace_metrics(ticker, collection.metrics)
        store.replace_checks(ticker, collection.checks)
        store.replace_year_end_changes(ticker, collection.annual.year_end_changes())
        store.replace_breakdown_figures(ticker, collection.breakdown_figures)
        _refresh_disclosures(store, collection)


def _refresh_disclosures(store: Store, collection: DerivedCompany) -> None:
    ticker = collection.company.ticker
    report = collection.latest_revenue_report()
    declared = set(store.no_breakdown_declarations(ticker))
    reported = {f.breakdown for f in collection.breakdown_figures if report and f.fiscal_year == report.fiscal_year}
    for name in BREAKDOWN_NAMES:
        if report and name not in reported and report.permits_absence(name, declared=name in declared):
            if name not in declared:
                store.add_no_breakdown_declaration(ticker, name)
        elif name in declared:
            store.remove_no_breakdown_declaration(ticker, name)
