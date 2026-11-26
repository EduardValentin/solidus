# Layout: <fixtures>/{company_tickers,submissions,company_facts}.json and <fixtures>/<accession>/<file>; any file may be stored gzipped as <name>.gz.
import copy
import gzip
import json
import sqlite3
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import NamedTuple
from pathlib import Path, PurePosixPath

from research_data.domain.line_items import REGISTRY
from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    Filing,
    InsiderTransaction,
    LineItemMapping,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    PriceQuote,
    PROJECTION_CASES,
    ProjectionCase,
    SavedDocument,
    SegmentFigure,
    Split,
    TextFigure,
)
from research_data.domain.tickers import ticker_symbol
from research_data.usecases.ports import SecUnavailable, Store, WebPage, WebUnavailable


class FakeSecSource:
    def __init__(self, fixtures: Path) -> None:
        self.fixtures = fixtures
        self.fail_on: set[str] = set()

    def company_tickers(self) -> dict:
        return json.loads(self._read(self.fixtures, "company_tickers.json"))

    def submissions(self, cik: str) -> dict:
        return json.loads(self._read(self.fixtures, "submissions.json"))

    def submissions_page(self, name: str) -> dict:
        return json.loads(self._read(self.fixtures, name))

    def company_facts(self, cik: str) -> dict:
        return json.loads(self._read(self.fixtures, "company_facts.json"))

    def filing_index(self, cik: str, accession: str) -> dict:
        return json.loads(self._read(self.fixtures / accession, "index.json"))

    def filing_file(self, cik: str, accession: str, name: str) -> bytes:
        return self._read(self.fixtures / accession, name)

    def _read(self, folder: Path, name: str) -> bytes:
        if name in self.fail_on:
            raise SecUnavailable(503, name)
        if (folder / name).exists():
            return (folder / name).read_bytes()
        if (folder / f"{name}.gz").exists():
            return gzip.decompress((folder / f"{name}.gz").read_bytes())
        raise SecUnavailable(404, name)


def edit_recent_filings(fixtures: Path, *, drop: tuple[str, ...] = (), add: tuple[dict, ...] = ()) -> None:
    path = fixtures / "submissions.json"
    submissions = json.loads(path.read_text())
    recent = submissions["filings"]["recent"]
    kept = [i for i, accession in enumerate(recent["accessionNumber"]) if accession not in drop]
    for column, values in recent.items():
        recent[column] = [values[i] for i in kept] + [filing[column] for filing in add]
    path.write_text(json.dumps(submissions))


class FakePriceSource:
    def __init__(self, close: float = 100.0, as_of: date = date(2026, 11, 18),
                 splits: tuple[Split, ...] = ()) -> None:
        self._quote = PriceQuote(as_of, close, "fake")
        self._splits = list(splits)

    def latest_close(self, ticker: str) -> PriceQuote:
        return self._quote

    def splits(self, ticker: str) -> list[Split]:
        return list(self._splits)


class FakeWebSource:
    def __init__(self) -> None:
        self.pages: dict[str, WebPage] = {}

    def fetch(self, url: str) -> WebPage:
        if url not in self.pages:
            raise WebUnavailable("the site answered 404")
        return self.pages[url]


class InMemoryWorkspaceFiles:
    def __init__(self, fail_on_save: int | None = None) -> None:
        self.files: dict[str, bytes] = {}
        self.fail_on_save = fail_on_save
        self.saves = 0

    def save(self, path: str, text: str) -> None:
        self.saves += 1
        if self.saves == self.fail_on_save:
            raise OSError(28, "No space left on device")
        self.files[path] = text.encode("utf-8")

    def read(self, path: str) -> bytes:
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def size(self, path: str) -> int | None:
        return len(self.files[path]) if path in self.files else None

    def resolved(self, path: str) -> str | None:
        parts = PurePosixPath(path).parts
        return None if path.startswith("/") or ".." in parts else PurePosixPath(*parts).as_posix()

    def files_under(self, folder: str, suffix: str) -> list[str]:
        return sorted(path for path in self.files if path.startswith(f"{folder}/") and path.endswith(suffix))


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
    companies: dict[str, CollectedCompany] = field(default_factory=dict)
    filings: dict[str, list[Filing]] = field(default_factory=dict)
    facts: dict[str, list[Fact]] = field(default_factory=dict)
    filed_rows: dict[str, list[_FiledRowEntry]] = field(default_factory=dict)
    segments: dict[str, list[_SegmentEntry]] = field(default_factory=dict)
    calculation_parents: dict[str, list[_ParentEntry]] = field(default_factory=dict)
    values: dict[str, list[LineItemValue]] = field(default_factory=dict)
    metrics: dict[str, list[MetricValue]] = field(default_factory=dict)
    checks: dict[str, list[CheckResult]] = field(default_factory=dict)
    mappings: dict[str, list[LineItemMapping]] = field(default_factory=dict)
    declarations: dict[str, list[NotReportedDeclaration]] = field(default_factory=dict)
    breakdowns: dict[str, list[Breakdown]] = field(default_factory=dict)
    breakdown_figures: dict[str, list[BreakdownFigure]] = field(default_factory=dict)
    insider_transactions: dict[str, list[InsiderTransaction]] = field(default_factory=dict)
    documents: dict[str, list[_DocumentEntry]] = field(default_factory=dict)
    text_figures: dict[str, list[TextFigure]] = field(default_factory=dict)
    prices: dict[str, tuple[date, float, str]] = field(default_factory=dict)
    splits: dict[str, list[Split]] = field(default_factory=dict)
    projection_cases: dict[str, list[ProjectionCase]] = field(default_factory=dict)


class InMemoryStore:
    def __init__(self, database: _Database) -> None:
        self._database = database
        self._depth = 0

    def close(self) -> None:
        pass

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

    def upsert_company(self, company: Company, role: str, collected_at: datetime) -> None:
        self._database.companies[company.ticker] = CollectedCompany(company, role, collected_at)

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
        self._database.segments[ticker] = [*kept, *(_SegmentEntry(accession, figure) for figure in figures)]

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None:
        kept = [entry for entry in self._database.calculation_parents.get(ticker, []) if entry.accession != accession]
        added = [_ParentEntry(accession, statement, child, parent)
                 for statement, by_child in parents.items() for child, parent in by_child.items()]
        self._database.calculation_parents[ticker] = [*kept, *added]

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]:
        return {entry.child: entry.parent for entry in self._database.calculation_parents.get(ticker, [])
                if (entry.accession, entry.statement) == (accession, statement)}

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

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None:
        self._database.checks[ticker] = list(checks)

    def mappings(self, ticker: str) -> list[LineItemMapping]:
        return list(self._database.mappings.get(ticker, []))

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None:
        saved = self._database.mappings.get(ticker, [])
        self._database.mappings[ticker] = _replaced(saved, mappings, lambda each: each.line_item == line_item)

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]:
        return list(self._database.declarations.get(ticker, []))

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None:
        def key(each: NotReportedDeclaration) -> tuple:
            return each.line_item, each.fiscal_year_from or 0, each.fiscal_year_to or 0

        saved = self._database.declarations.setdefault(ticker, [])
        if all(key(each) != key(declaration) for each in saved):
            saved.append(declaration)

    def breakdowns(self, ticker: str) -> list[Breakdown]:
        return list(self._database.breakdowns.get(ticker, []))

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None:
        saved = self._database.breakdowns.get(ticker, [])
        self._database.breakdowns[ticker] = _replaced(saved, breakdowns, lambda each: each.name == name)

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None:
        self._database.breakdown_figures[ticker] = list(figures)

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None:
        self._database.insider_transactions[ticker] = list(rows)

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None:
        kept = [entry for entry in self._database.documents.get(ticker, []) if entry.path != path]
        self._database.documents[ticker] = [*kept, _DocumentEntry(kind, accession, period_end, path, url, saved_at)]

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None:
        kept = [each for each in self._database.text_figures.get(ticker, [])
                if (each.name, each.period) != (figure.name, figure.period)]
        self._database.text_figures[ticker] = [*kept, figure]

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None:
        self._database.prices[ticker] = (as_of, close, source)

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None:
        self._database.splits[ticker] = list(splits)

    def replace_projection_case(self, ticker: str, case: ProjectionCase) -> None:
        kept = [each for each in self._database.projection_cases.get(ticker, []) if each.case != case.case]
        self._database.projection_cases[ticker] = [*kept, case]

    def projection_cases(self, ticker: str) -> list[ProjectionCase]:
        return sorted(self._database.projection_cases.get(ticker, []),
                      key=lambda case: PROJECTION_CASES.index(case.case))

    def price(self, ticker: str) -> PriceQuote | None:
        saved = self._database.prices.get(ticker)
        return None if saved is None else PriceQuote(*saved)

    def splits(self, ticker: str) -> list[Split]:
        return sorted(self._database.splits.get(ticker, []), key=lambda split: split.date)

    def companies(self) -> list[CollectedCompany]:
        return [self._database.companies[ticker] for ticker in sorted(self._database.companies)]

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

    def labels(self, ticker: str) -> dict[str, str]:
        ordered = sorted(self._ordered_filed_rows(ticker), key=lambda entry: entry.fiscal_year)
        return {entry.row.concept: entry.row.label for entry in ordered}

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]:
        return sorted(self._database.breakdown_figures.get(ticker, []),
                      key=lambda f: _sqlite_order(f.breakdown, f.fiscal_year, f.position))

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]:
        return sorted(self._database.insider_transactions.get(ticker, []),
                      key=lambda t: _sqlite_order(t.date, t.insider, t.code, t.shares, t.accession, t.price))

    def text_figures(self) -> list[TextFigure]:
        every = [(ticker, figure) for ticker, figures in self._database.text_figures.items() for figure in figures]
        by_ticker_name_period = sorted(every, key=lambda pair: _sqlite_order(pair[0], pair[1].name, pair[1].period))
        return [figure for _, figure in by_ticker_name_period]

    def documents_at(self, path: str) -> list[SavedDocument]:
        found = [(ticker, SavedDocument(entry.kind, entry.url, entry.saved_at))
                 for ticker, entries in self._database.documents.items()
                 for entry in entries if entry.path == path]
        return [document for _, document in sorted(found, key=lambda pair: pair[0])]

    def _ordered_filed_rows(self, ticker: str) -> list[_FiledRowEntry]:
        return sorted(self._database.filed_rows.get(ticker, []),
                      key=lambda entry: _sqlite_order(
                          entry.accession, entry.row.statement, entry.row.position, entry.row.period.end))


def _refused_as_read_only(*arguments, **keywords):
    raise sqlite3.OperationalError("attempt to write a readonly database")


class _ReadOnlyInMemoryStore(InMemoryStore):
    pass


for _writer in (name for name in vars(Store) if not name.startswith("_")):
    setattr(_ReadOnlyInMemoryStore, _writer, _refused_as_read_only)


class InMemoryStorage:
    def __init__(self) -> None:
        self._databases: dict[str, _Database] = {}

    def open(self, subject: str) -> InMemoryStore:
        return InMemoryStore(self._databases.setdefault(ticker_symbol(subject), _Database()))

    def open_read_only(self, subject: str) -> InMemoryStore:
        symbol = ticker_symbol(subject)
        if symbol not in self._databases:
            raise FileNotFoundError(symbol)
        return _ReadOnlyInMemoryStore(self._databases[symbol])

    def holds(self, subject: str) -> bool:
        return ticker_symbol(subject) in self._databases

    def subjects(self) -> list[str]:
        return sorted(self._databases)


class RecordingOperations:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.failure: Exception | None = None
        self.while_running: Callable[[str], None] = lambda operation: None

    def _call(self, operation: str, **arguments):
        self.calls.append((operation, arguments))
        self.while_running(operation)
        if self.failure is not None:
            raise self.failure
        return [{"row": operation}] if operation == "read_statement_as_filed" else {"operation": operation}

    def collect_company(self, *, subject, ticker):
        return self._call("collect_company", subject=subject, ticker=ticker)

    def collect_documents(self, *, subject, ticker):
        return self._call("collect_documents", subject=subject, ticker=ticker)

    def collect_price(self, *, subject, ticker):
        return self._call("collect_price", subject=subject, ticker=ticker)

    def read_statement_as_filed(self, *, subject, ticker, statement, fiscal_year):
        return self._call("read_statement_as_filed", subject=subject, ticker=ticker, statement=statement,
                          fiscal_year=fiscal_year)

    def propose_mapping(self, *, subject, ticker, line_item, expression, fiscal_year_from, fiscal_year_to):
        return self._call("propose_mapping", subject=subject, ticker=ticker, line_item=line_item,
                          expression=expression, fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def declare_not_reported(self, *, subject, ticker, line_item, fiscal_year_from, fiscal_year_to):
        return self._call("declare_not_reported", subject=subject, ticker=ticker, line_item=line_item,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def record_text_figure(self, *, subject, ticker, name, period, number_as_written, scale, unit, document,
                           passage, scale_passage):
        return self._call("record_text_figure", subject=subject, ticker=ticker, name=name, period=period,
                          number_as_written=number_as_written, scale=scale, unit=unit, document=document,
                          passage=passage, scale_passage=scale_passage)

    def read_data(self, *, subject, table, ticker, filters, limit, offset):
        return self._call("read_data", subject=subject, table=table, ticker=ticker, filters=filters,
                          limit=limit, offset=offset)

    def propose_breakdown(self, *, subject, ticker, name, members, fiscal_year_from, fiscal_year_to):
        return self._call("propose_breakdown", subject=subject, ticker=ticker, name=name, members=members,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def compute_projections(self, *, subject, case, stage, assumptions):
        return self._call("compute_projections", subject=subject, case=case, stage=stage, assumptions=assumptions)

    def read_table(self, *, subject, table):
        return self._call("read_table", subject=subject, table=table)

    def place_tables(self, *, subject, report):
        return self._call("place_tables", subject=subject, report=report)

    def check_report(self, *, subject, report):
        return self._call("check_report", subject=subject, report=report)

    def save_web_document(self, *, subject, ticker, url, name):
        return self._call("save_web_document", subject=subject, ticker=ticker, url=url, name=name)

    def update_index(self):
        return self._call("update_index")
