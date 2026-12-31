import copy
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import NamedTuple

from solidus.kernel.line_items import REGISTRY
from solidus.kernel.reuse import BreakdownExample, reusable_mapping
from solidus.kernel.periods import is_annual
from solidus.kernel.year_end_changes import YearEndChange
from solidus.kernel.records import (
    Breakdown,
    BreakdownFigure,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    GapEvidence,
    Filing,
    InsiderTransaction,
    KnownCompany,
    LineItemMapping,
    MappingExample,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    PriceQuote,
    SavedDocument,
    SegmentFigure,
    Split,
    StoredDocument,
    TextFigure,
)
from solidus.collection.ports.errors import DatabaseBusy
from solidus.collection.ports.company_store import check_columns, readable_table


def _replaced[T](saved: Sequence[T], wanted: Sequence[T], in_scope: Callable[[T], bool]) -> list[T]:
    carried, fresh = list(wanted[:-1]), list(wanted[-1:])
    kept = []
    for record in saved:
        if not in_scope(record):
            kept.append(record)
        elif record in carried:
            carried.remove(record)
            kept.append(record)
    return [*kept, *carried, *fresh]


def _sqlite_order(*parts):
    return tuple((part is not None, part) for part in parts)


LABEL_SEPARATOR = " | "
TRUE_SPELLINGS = frozenset({"true", "t", "yes", "y", "on", "1"})
FALSE_SPELLINGS = frozenset({"false", "f", "no", "n", "off", "0"})


ANNUAL_STATEMENTS = ("income", "balance", "cash_flow")
QUARTERLY_PERIODS = ("Q", "TTM")


class _FiledRowEntry(NamedTuple):
    fiscal_year: int
    accession: str
    row: FiledRow


class _SegmentEntry(NamedTuple):
    accession: str
    figure: SegmentFigure


class _ParentEntry(NamedTuple):
    accession: str
    statement: str
    child: str
    parent: str


class _DocumentEntry(NamedTuple):
    kind: str
    accession: str
    period_end: date | None
    path: str
    url: str | None
    saved_at: datetime | None


@dataclass
class _Database:
    companies: dict[str, KnownCompany] = field(default_factory=dict)
    filings: dict[str, list[Filing]] = field(default_factory=dict)
    facts: dict[str, list[Fact]] = field(default_factory=dict)
    filed_rows: dict[str, list[_FiledRowEntry]] = field(default_factory=dict)
    segments: dict[str, list[_SegmentEntry]] = field(default_factory=dict)
    calculation_parents: dict[str, list[_ParentEntry]] = field(default_factory=dict)
    values: dict[str, list[LineItemValue]] = field(default_factory=dict)
    metrics: dict[str, list[MetricValue]] = field(default_factory=dict)
    checks: dict[str, list[CheckResult]] = field(default_factory=dict)
    year_end_changes: dict[str, list[YearEndChange]] = field(default_factory=dict)
    mappings: dict[str, list[LineItemMapping]] = field(default_factory=dict)
    evidence: dict[tuple[str, str, int], GapEvidence] = field(default_factory=dict)
    declarations: dict[str, list[NotReportedDeclaration]] = field(default_factory=dict)
    no_breakdown_declarations: dict[str, list[str]] = field(default_factory=dict)
    breakdowns: dict[str, list[Breakdown]] = field(default_factory=dict)
    breakdown_figures: dict[str, list[BreakdownFigure]] = field(default_factory=dict)
    insider_transactions: dict[str, list[InsiderTransaction]] = field(default_factory=dict)
    documents: dict[str, list[_DocumentEntry]] = field(default_factory=dict)
    text_figures: dict[str, list[TextFigure]] = field(default_factory=dict)
    histories: dict[str, dict] = field(default_factory=dict)
    prices: dict[str, tuple[date, float, str]] = field(default_factory=dict)
    splits: dict[str, list[Split]] = field(default_factory=dict)
    peer_links: set[tuple[str, str]] = field(default_factory=set)


def _moment(value: datetime | None) -> datetime | None:
    if value is not None and value.utcoffset() is None:
        raise ValueError("a stored moment must carry a time zone")
    return value


class InMemoryReader:
    def __init__(self, database: _Database) -> None:
        self._database = database
        self._depth = 0

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1

    def peers(self, ticker: str) -> list[str]:
        return sorted(peer for owner, peer in self._database.peer_links if owner == ticker)

    def close(self) -> None:
        pass

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]:
        return {entry.child: entry.parent for entry in self._database.calculation_parents.get(ticker, [])
                if (entry.accession, entry.statement) == (accession, statement)}

    def breakdown_examples(self, ticker: str) -> set[BreakdownExample]:
        return {example for other, items in self._database.breakdowns.items() if other != ticker for b in items
                if (example := BreakdownExample.from_breakdown(b))
                if any(f.breakdown == b.name and b.years.covers(f.fiscal_year) and f.value is not None
                       for f in self._database.breakdown_figures.get(other, []))}

    def mapping_examples(self, ticker: str) -> set[MappingExample]:
        examples = {
            MappingExample(m.line_item, r.concept, r.label, r.unit, r.negated, r.is_total, r.statement == "note")
            for other, mappings in self._database.mappings.items() if other != ticker
            for m in mappings if not m.company_only
            for v in self.line_item_values(other)
            if v.line_item == m.line_item and v.expression == m.expression and m.years.covers(v.fiscal_year)
            and v.status == "resolved" and v.period_type == "FY"
            for year, _, r in self._database.filed_rows.get(other, [])
            if year == v.fiscal_year and r.period.end == v.period_end and (
                (m.origin == "agent" and r.statement == REGISTRY[v.line_item].statement) or
                (m.origin == "agent_note" and r.statement == "note" and REGISTRY[v.line_item].statement == "balance"))
            and (r.period.is_instant if r.statement in ("balance", "note") else is_annual(r.period))
            and r.concept == v.expression and r.value == v.value and r.unit is not None and r.value != 0
        }
        return {e for e in examples if reusable_mapping(e)}

    def mappings(self, ticker: str) -> list[LineItemMapping]:
        return list(self._database.mappings.get(ticker, []))

    def gap_evidence(self, ticker: str) -> list[GapEvidence]:
        return sorted((e for (company, _, _), e in self._database.evidence.items() if company == ticker),
                      key=lambda e: (-e.fiscal_year, e.line_item))

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]:
        return list(self._database.declarations.get(ticker, []))

    def no_breakdown_declarations(self, ticker: str) -> list[str]:
        return sorted(self._database.no_breakdown_declarations.get(ticker, []))

    def breakdowns(self, ticker: str) -> list[Breakdown]:
        return list(self._database.breakdowns.get(ticker, []))

    def annual_shares(self, ticker: str) -> list[LineItemValue]:
        return [v for v in self._database.values.get(ticker, [])
                if v.line_item == "shares_outstanding" and v.period_type == "FY"]

    def price_history(self, ticker: str) -> dict | None:
        return self._database.histories.get(ticker, {}).get("history")

    def price(self, ticker: str) -> PriceQuote | None:
        saved = self._database.prices.get(ticker)
        return None if saved is None else PriceQuote(*saved)

    def splits(self, ticker: str) -> list[Split]:
        return sorted(self._database.splits.get(ticker, []), key=lambda split: split.date)

    def companies(self) -> list[CollectedCompany]:
        return [CollectedCompany(each.company, each.collected_at) for each in self.known_companies()
                if each.collected_at is not None]

    def known_companies(self) -> list[KnownCompany]:
        return [self._database.companies[ticker] for ticker in sorted(self._database.companies)]

    def known_company(self, ticker: str) -> KnownCompany | None:
        return self._database.companies.get(ticker)

    def line_item_values(self, ticker: str, fiscal_year: int | None = None) -> list[LineItemValue]:
        values = [each for each in self._database.values.get(ticker, [])
                  if fiscal_year is None or each.fiscal_year == fiscal_year]
        annual = [each for each in values if each.period_type == "FY"]
        statements = [
            sorted((each for each in annual if REGISTRY[each.line_item].statement == statement),
                   key=lambda v: _sqlite_order(v.fiscal_year, v.line_item))
            for statement in ANNUAL_STATEMENTS]
        quarters = sorted((each for each in values if each.period_type in QUARTERLY_PERIODS),
                          key=lambda v: _sqlite_order(v.fiscal_year, v.fiscal_quarter, v.period_type, v.line_item))
        return [each for group in (*statements, quarters) for each in group]

    def metrics(self, ticker: str) -> list[MetricValue]:
        return sorted(self._database.metrics.get(ticker, []),
                      key=lambda m: _sqlite_order(m.fiscal_year, m.fiscal_quarter, m.period_type, m.metric))

    def year_end_changes(self, ticker: str) -> list[YearEndChange]:
        return sorted(self._database.year_end_changes.get(ticker, []), key=lambda change: change.year_after)

    def filings(self, ticker: str) -> list[Filing]:
        return list(self._database.filings.get(ticker, []))

    def filed_rows_by_accession(self, ticker: str, statement: str, fiscal_year: int,
                                period_end: date) -> dict[str, list[FiledRow]]:
        by_accession: dict[str, list[FiledRow]] = {}
        for entry in self._ordered_filed_rows(ticker):
            row = entry.row
            if (entry.fiscal_year, row.statement, row.period.end) == (fiscal_year, statement, period_end):
                by_accession.setdefault(entry.accession, []).append(row)
        return by_accession

    def filed_rows(self, ticker: str, accession: str, statement: str) -> list[FiledRow]:
        return [entry.row for entry in self._ordered_filed_rows(ticker)
                if (entry.accession, entry.row.statement) == (accession, statement)]

    def segments(self, ticker: str, accession: str) -> list[SegmentFigure]:
        return [entry.figure for entry in self._database.segments.get(ticker, []) if entry.accession == accession]

    def labels(self, ticker: str) -> dict[str, str]:
        ordered = sorted(self._ordered_filed_rows(ticker), key=lambda entry: entry.fiscal_year)
        return {entry.row.concept: entry.row.label for entry in ordered}

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]:
        return sorted(self._database.breakdown_figures.get(ticker, []),
                      key=lambda f: _sqlite_order(f.breakdown, f.fiscal_year, f.position))

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]:
        return sorted(self._database.insider_transactions.get(ticker, []),
                      key=lambda t: _sqlite_order(t.date, t.insider, t.code, t.shares, t.accession, t.price))

    def text_figures(self, ticker: str) -> list[TextFigure]:
        figures = self._database.text_figures.get(ticker, [])
        return sorted(figures, key=lambda figure: _sqlite_order(figure.name, figure.period))

    def documents_at(self, path: str) -> list[SavedDocument]:
        found = [(ticker, SavedDocument(entry.kind, entry.url, entry.saved_at))
                 for ticker, entries in self._database.documents.items()
                 for entry in entries if entry.path == path]
        return [document for _, document in sorted(found, key=lambda pair: pair[0])]

    def documents(self, ticker: str) -> list[StoredDocument]:
        entries = sorted(self._database.documents.get(ticker, []), key=lambda entry: entry.path)
        entries.sort(key=lambda entry: entry.period_end or date.min, reverse=True)
        return [StoredDocument(entry.kind, entry.period_end, entry.path, entry.url, entry.saved_at, entry.accession)
                for entry in entries]

    def rows(self, table: str, ticker: str | None = None, /, **filters) -> list[dict]:
        readable = readable_table(table)
        check_columns(table, filters)
        built = [{column: row[column] for column in readable.columns} for row in _ROW_BUILDERS[table](self._database)]
        ordered = sorted(built, key=lambda row: _sqlite_order(*(row[column] for column in readable.order)))
        wanted = [*filters.items(), *([("ticker", ticker)] if ticker is not None else [])]
        return [row for row in ordered if all(_matches(row[name], value) for name, value in wanted)]

    def _ordered_filed_rows(self, ticker: str) -> list[_FiledRowEntry]:
        return sorted(self._database.filed_rows.get(ticker, []),
                      key=lambda entry: _sqlite_order(
                          entry.accession, entry.row.statement, entry.row.position, entry.row.period.end))


class InMemoryStore(InMemoryReader):
    def __init__(self, database: _Database, storage: "InMemoryStorage") -> None:
        super().__init__(database)
        self._storage = storage

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth > 0:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        before = copy.deepcopy(self._database)
        self._depth = 1
        try:
            yield
        except BaseException:
            self._database.__dict__.update(before.__dict__)
            raise
        finally:
            self._depth = 0

    def lock_company(self, ticker: str) -> None:
        if self._depth == 0:
            raise RuntimeError("lock_company needs an open transaction")
        if self._storage.busy:
            raise DatabaseBusy()

    def link_peer(self, ticker: str, peer: str) -> None:
        self._database.peer_links.add((ticker, peer))

    def unlink_peer(self, ticker: str, peer: str) -> None:
        self._database.peer_links.discard((ticker, peer))

    def register_company(self, company: Company) -> None:
        self._database.companies.setdefault(company.ticker, KnownCompany(company, False, None, None, None))

    def upsert_company(self, company: Company, collected_at: datetime) -> None:
        known = self._database.companies.get(company.ticker)
        collected_at = _moment(collected_at)
        if known is None:
            known = KnownCompany(company, False, None, None, None)
        self._database.companies[company.ticker] = replace(known, company=company, collected_at=collected_at)

    def mark_favourite(self, ticker: str) -> None:
        self._change(ticker, favourite=True)

    def unmark_favourite(self, ticker: str) -> None:
        self._change(ticker, favourite=False)

    def mark_loaded(self, ticker: str, at: datetime) -> None:
        known = self._database.companies.get(ticker)
        _moment(at)
        if known is not None:
            self._change(ticker, refreshed_at=at, loaded_at=known.loaded_at or at)

    def _change(self, ticker: str, **changes: object) -> None:
        if ticker in self._database.companies:
            self._database.companies[ticker] = replace(self._database.companies[ticker], **changes)

    def replace_filings(self, ticker: str, filings: Sequence[Filing]) -> None:
        self._database.filings[ticker] = sorted(filings, key=lambda f: _sqlite_order(f.filed, f.accession))

    def replace_facts(self, ticker: str, facts: Sequence[Fact]) -> None:
        self._database.facts[ticker] = list(facts)

    def replace_filed_rows(self, ticker: str, fiscal_year: int, accession: str, rows: Sequence[FiledRow]) -> None:
        kept = [entry for entry in self._database.filed_rows.get(ticker, []) if entry.accession != accession]
        ordered = sorted(rows, key=lambda r: _sqlite_order(r.statement, r.position, r.period.end, r.period.start))
        self._database.filed_rows[ticker] = [*kept, *(_FiledRowEntry(fiscal_year, accession, row) for row in ordered)]

    def replace_segments(self, ticker: str, accession: str, figures: Sequence[SegmentFigure]) -> None:
        kept = [entry for entry in self._database.segments.get(ticker, []) if entry.accession != accession]
        ordered = sorted(figures, key=lambda f: _sqlite_order(f.concept, f.dimensions, f.period.end, f.period.start))
        self._database.segments[ticker] = [*kept, *(_SegmentEntry(accession, figure) for figure in ordered)]

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None:
        kept = [entry for entry in self._database.calculation_parents.get(ticker, []) if entry.accession != accession]
        added = [_ParentEntry(accession, statement, child, parent)
                 for statement, by_child in parents.items() for child, parent in by_child.items()]
        self._database.calculation_parents[ticker] = [*kept, *added]

    def prune_filed(self, ticker: str, keep_accessions: Collection[str]) -> None:
        database = self._database
        database.filed_rows[ticker] = [entry for entry in database.filed_rows.get(ticker, [])
                                       if entry.accession in keep_accessions]
        database.segments[ticker] = [entry for entry in database.segments.get(ticker, [])
                                     if entry.accession in keep_accessions]
        database.calculation_parents[ticker] = [entry for entry in database.calculation_parents.get(ticker, [])
                                                if entry.accession in keep_accessions]

    def replace_values(self, ticker: str, values: Sequence[LineItemValue]) -> None:
        self._database.values[ticker] = list(values)

    def replace_metrics(self, ticker: str, metrics: Sequence[MetricValue]) -> None:
        self._database.metrics[ticker] = list(metrics)

    def replace_year_end_changes(self, ticker: str, changes: Sequence[YearEndChange]) -> None:
        self._database.year_end_changes[ticker] = list(changes)

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None:
        self._database.checks[ticker] = list(checks)

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None:
        saved = self._database.mappings.get(ticker, [])
        self._database.mappings[ticker] = _replaced(saved, mappings, lambda each: each.line_item == line_item)

    def save_gap_evidence(self, ticker: str, evidence: GapEvidence) -> None:
        self._database.evidence[ticker, evidence.line_item, evidence.fiscal_year] = evidence

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None:
        def key(each: NotReportedDeclaration) -> tuple:
            return each.line_item, each.fiscal_year_from or 0, each.fiscal_year_to or 0

        saved = self._database.declarations.setdefault(ticker, [])
        if all(key(each) != key(declaration) for each in saved):
            saved.append(declaration)

    def add_no_breakdown_declaration(self, ticker: str, name: str) -> None:
        saved = self._database.no_breakdown_declarations.setdefault(ticker, [])
        if name not in saved:
            saved.append(name)

    def remove_no_breakdown_declaration(self, ticker: str, name: str) -> None:
        declared = self._database.no_breakdown_declarations.get(ticker, [])
        if name in declared:
            declared.remove(name)

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None:
        saved = self._database.breakdowns.get(ticker, [])
        self._database.breakdowns[ticker] = _replaced(saved, breakdowns, lambda each: each.name == name)

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None:
        self._database.breakdown_figures[ticker] = list(figures)

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None:
        self._database.insider_transactions[ticker] = list(rows)

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None:
        entry = _DocumentEntry(kind, accession, period_end, path, url, _moment(saved_at))
        kept = [each for each in self._database.documents.get(ticker, []) if each.path != path]
        self._database.documents[ticker] = [*kept, entry]

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None:
        _moment(None if figure.saved_at is None else datetime.fromisoformat(figure.saved_at))
        kept = [each for each in self._database.text_figures.get(ticker, [])
                if (each.name, each.period) != (figure.name, figure.period)]
        self._database.text_figures[ticker] = [*kept, figure]

    def set_price_history(self, ticker: str, source: str, history: dict) -> None:
        self._database.histories[ticker] = {"ticker": ticker, "source": source, "history": history}

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None:
        self._database.prices[ticker] = (as_of, close, source)

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None:
        self._database.splits[ticker] = list(splits)


def _plain(value):
    return value.isoformat() if isinstance(value, date) else value


def _filter_text(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(_plain(value))


def _matches(cell, wanted) -> bool:
    if wanted is None:
        return cell is None
    if cell is None:
        return False
    text = _filter_text(wanted)
    if isinstance(cell, bool):
        return text.lower() in (TRUE_SPELLINGS if cell else FALSE_SPELLINGS)
    if isinstance(cell, (int, float)):
        try:
            return float(text) == float(cell)
        except ValueError:
            return False
    return text == str(cell)


def _each[T](by_ticker: Mapping[str, Sequence[T]]) -> Iterator[tuple[str, T]]:
    for ticker, records in by_ticker.items():
        for record in records:
            yield ticker, record


def _line_item_rows(database: _Database, wanted: Callable[[LineItemValue], bool]) -> list[dict]:
    return [
        {"ticker": ticker, "line_item": v.line_item, "statement": REGISTRY[v.line_item].statement,
         "period_type": v.period_type, "fiscal_year": v.fiscal_year, "fiscal_quarter": v.fiscal_quarter,
         "period_end": _plain(v.period_end), "value": v.value, "status": v.status, "expression": v.expression,
         "detail": v.detail}
        for ticker, v in _each(database.values) if wanted(v)]


def _statement_rows(statement: str) -> Callable[[_Database], list[dict]]:
    return lambda database: _line_item_rows(
        database, lambda v: v.period_type == "FY" and REGISTRY[v.line_item].statement == statement)


def _saved_at(moment: datetime | str | None) -> str | None:
    if moment is None:
        return None
    return (moment if isinstance(moment, datetime) else datetime.fromisoformat(moment)).isoformat()


_ROW_BUILDERS: Mapping[str, Callable[[_Database], list[dict]]] = {
    "companies": lambda d: [
        {"ticker": ticker, "cik": each.company.cik, "name": each.company.name,
         "fiscal_year_end": each.company.fiscal_year_end, "collected_at": _saved_at(each.collected_at),
         "favourite": each.favourite, "loaded_at": _saved_at(each.loaded_at),
         "refreshed_at": _saved_at(each.refreshed_at), "sic": each.company.sic}
        for ticker, each in d.companies.items()],
    "peer_links": lambda d: [{"ticker": ticker, "peer": peer} for ticker, peer in d.peer_links],
    "income_statement": _statement_rows("income"),
    "balance_sheet": _statement_rows("balance"),
    "cash_flow": _statement_rows("cash_flow"),
    "quarters": lambda d: _line_item_rows(d, lambda v: v.period_type in QUARTERLY_PERIODS),
    "metrics": lambda d: [
        {"ticker": ticker, "metric": m.metric, "period_type": m.period_type, "fiscal_year": m.fiscal_year,
         "fiscal_quarter": m.fiscal_quarter, "value": m.value, "inputs": ",".join(m.inputs),
         "inputs_not_reported": ",".join(m.inputs_not_reported)}
        for ticker, m in _each(d.metrics)],
    "segments": lambda d: [
        {"ticker": ticker, "accession": entry.accession, "concept": entry.figure.concept,
         "concept_label": entry.figure.concept_label, "dimensions": [list(each) for each in entry.figure.dimensions],
         "member_labels": LABEL_SEPARATOR.join(entry.figure.member_labels),
         "period_start": _plain(entry.figure.period.start), "period_end": _plain(entry.figure.period.end),
         "value": entry.figure.value}
        for ticker, entry in _each(d.segments)],
    "filed_statement": lambda d: [
        {"ticker": ticker, "fiscal_year": entry.fiscal_year, "accession": entry.accession,
         "statement": entry.row.statement, "position": entry.row.position, "depth": entry.row.depth,
         "concept": entry.row.concept, "label": entry.row.label, "is_total": entry.row.is_total,
         "period_start": _plain(entry.row.period.start), "period_end": _plain(entry.row.period.end),
         "value": entry.row.value, "negated": entry.row.negated, "unit": entry.row.unit}
        for ticker, entry in _each(d.filed_rows)],
    "mappings": lambda d: [
        {"ticker": ticker, "line_item": m.line_item, "expression": m.expression,
         "fiscal_year_from": m.fiscal_year_from, "fiscal_year_to": m.fiscal_year_to, "origin": m.origin, "company_only": m.company_only}
        for ticker, m in _each(d.mappings)],
    "declarations": lambda d: [
        {"ticker": ticker, "line_item": each.line_item, "fiscal_year_from": each.fiscal_year_from,
         "fiscal_year_to": each.fiscal_year_to}
        for ticker, each in _each(d.declarations)],
    "no_breakdown_declarations": lambda d: [
        {"ticker": ticker, "name": name} for ticker, name in _each(d.no_breakdown_declarations)],
    "breakdowns": lambda d: [
        {"ticker": ticker, "name": b.name, "line_item": b.line_item,
         "members": [{"name": member.name, "tags": list(member.tags)} for member in b.members],
         "fiscal_year_from": b.fiscal_year_from, "fiscal_year_to": b.fiscal_year_to, "company_only": b.company_only}
        for ticker, b in _each(d.breakdowns)],
    "breakdown_figures": lambda d: [
        {"ticker": ticker, "breakdown": f.breakdown, "member": f.member, "position": f.position,
         "fiscal_year": f.fiscal_year, "period_end": _plain(f.period_end), "value": f.value,
         "share_pct": f.share_pct, "growth_pct": f.growth_pct}
        for ticker, f in _each(d.breakdown_figures)],
    "year_end_changes": lambda d: [
        {"ticker": ticker, "year_before": c.year_before, "ended": _plain(c.ended), "year_after": c.year_after,
         "started": _plain(c.started), "ended_after": _plain(c.ended_after)}
        for ticker, c in _each(d.year_end_changes)],
    "checks": lambda d: [
        {"ticker": ticker, "name": c.name, "fiscal_year": c.fiscal_year, "status": c.status, "detail": c.detail}
        for ticker, c in _each(d.checks)],
    "insider_transactions": lambda d: [
        {"ticker": ticker, "accession": t.accession, "form": t.form, "insider": t.insider, "role": t.role,
         "date": _plain(t.date), "code": t.code, "direction": t.direction, "shares": t.shares, "price": t.price,
         "open_market": t.open_market}
        for ticker, t in _each(d.insider_transactions)],
    "documents": lambda d: [
        {"ticker": ticker, "kind": e.kind, "accession": e.accession, "period_end": _plain(e.period_end),
         "path": e.path, "url": e.url, "saved_at": _saved_at(e.saved_at)}
        for ticker, e in _each(d.documents)],
    "text_figures": lambda d: [
        {"ticker": ticker, "name": f.name, "period": f.period, "value": f.value, "unit": f.unit,
         "document": f.document, "passage": f.passage, "passage_sha256": f.passage_sha256,
         "source_url": f.source_url, "saved_at": _saved_at(f.saved_at)}
        for ticker, f in _each(d.text_figures)],
    "price_history": lambda d: list(d.histories.values()),
    "price": lambda d: [
        {"ticker": ticker, "as_of": _plain(as_of), "close": close, "source": source}
        for ticker, (as_of, close, source) in d.prices.items()],
    "filings": lambda d: [
        {"ticker": ticker, "accession": f.accession, "form": f.form, "filed": _plain(f.filed),
         "period_end": _plain(f.period_end), "primary_document": f.primary_document, "items": f.items}
        for ticker, f in _each(d.filings)],
    "facts": lambda d: [
        {"ticker": ticker, "concept": f.concept, "unit": f.unit, "period_start": _plain(f.period.start),
         "period_end": _plain(f.period.end), "value": f.value, "accession": f.accession, "form": f.form,
         "filed": _plain(f.filed)}
        for ticker, f in _each(d.facts)],
    "splits": lambda d: [
        {"ticker": ticker, "date": _plain(s.date), "ratio": s.ratio} for ticker, s in _each(d.splits)],
}


class InMemoryStorage:
    def __init__(self) -> None:
        self._database = _Database()
        self.busy = False

    def open(self) -> InMemoryStore:
        return InMemoryStore(self._database, self)

    def open_read_only(self) -> InMemoryReader:
        return InMemoryReader(self._database)

    def check_table(self, table: str) -> None:
        readable_table(table)

    def rows(self, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]:
        return self.open_read_only().rows(table, ticker, **filters)
