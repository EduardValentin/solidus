import json
import logging
import sqlite3
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from datetime import date, datetime
from importlib import resources
from pathlib import Path, PurePath

from research_data.domain.line_items import REGISTRY
from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    CheckResult,
    Company,
    Fact,
    Filing,
    FiledRow,
    InsiderTransaction,
    LineItemMapping,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    Period,
    PriceQuote,
    SegmentFigure,
    Split,
    TextFigure,
)

SCHEMA_VERSION = 1
LOCK_TIMEOUT_SECONDS = 5.0
PRIMARY_RESULT_CODE = 0xFF
NOT_A_DATABASE_CODES = (sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT)
LABEL_SEPARATOR = " | "
BOOLEAN_COLUMNS = frozenset({"is_total", "negated", "open_market"})

logger = logging.getLogger(__name__)

_SOURCES = {
    "companies": ("company", ("ticker",)),
    "income_statement": ("income_statement", ("ticker", "fiscal_year", "line_item")),
    "balance_sheet": ("balance_sheet", ("ticker", "fiscal_year", "line_item")),
    "cash_flow": ("cash_flow", ("ticker", "fiscal_year", "line_item")),
    "quarters": ("quarters", ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "line_item")),
    "metrics": ("metric_value", ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "metric")),
    "segments": ("segment_figure", ("ticker", "accession", "concept", "dimensions", "period_end")),
    "filed_statement": ("filed_row", ("ticker", "accession", "statement", "position", "period_end")),
    "mappings": ("mapping", ("id",)),
    "declarations": ("not_reported_declaration", ("ticker", "line_item", "fiscal_year_from", "fiscal_year_to")),
    "breakdowns": ("breakdown", ("id",)),
    "breakdown_figures": ("breakdown_figure", ("ticker", "breakdown", "fiscal_year", "position")),
    "checks": ("check_result", ("ticker", "name", "fiscal_year")),
    "insider_transactions": ("insider_transaction", ("ticker", "date", "insider", "code", "shares", "accession")),
    "documents": ("document", ("ticker", "path")),
    "text_figures": ("text_figure", ("ticker", "name", "period")),
    "price": ("price", ("ticker",)),
    "filings": ("filing", ("ticker", "filed", "accession")),
    "facts": ("fact", ("ticker", "concept", "period_end", "filed", "period_start", "unit", "accession", "value")),
    "splits": ("split", ("ticker", "date")),
}
TABLES = tuple(_SOURCES)


class UnknownTable(ValueError):
    pass


class SchemaMismatch(Exception):
    pass


class NotAResearchDatabase(SchemaMismatch):
    def __init__(self, path: PurePath) -> None:
        super().__init__(f"this file is not a readable research database: {path.as_posix()}")


class UnknownColumn(ValueError):
    pass


class DatabaseBusy(Exception):
    def __init__(self) -> None:
        super().__init__("another operation is writing to this database; try again shortly")


@contextmanager
def _busy_raised_as_database_busy() -> Iterator[None]:
    try:
        yield
    except sqlite3.OperationalError as error:
        if getattr(error, "sqlite_errorcode", 0) & PRIMARY_RESULT_CODE == sqlite3.SQLITE_BUSY:
            raise DatabaseBusy() from error
        raise


class _Connection(sqlite3.Connection):
    def execute(self, sql: str, parameters=(), /) -> sqlite3.Cursor:
        with _busy_raised_as_database_busy():
            return super().execute(sql, parameters)

    def executemany(self, sql: str, parameters, /) -> sqlite3.Cursor:
        with _busy_raised_as_database_busy():
            return super().executemany(sql, parameters)


def _connect(database: str, *, uri: bool = False) -> sqlite3.Connection:
    return sqlite3.connect(database, timeout=LOCK_TIMEOUT_SECONDS, isolation_level=None, factory=_Connection, uri=uri)


@contextmanager
def _refusing_a_file_that_is_not_a_database(path: Path) -> Iterator[None]:
    try:
        yield
    except sqlite3.DatabaseError as error:
        if getattr(error, "sqlite_errorcode", 0) & PRIMARY_RESULT_CODE in NOT_A_DATABASE_CODES:
            raise NotAResearchDatabase(path) from error
        raise


def _roll_back_a_killed_writer(path: Path) -> None:
    with _refusing_a_file_that_is_not_a_database(path):
        with closing(_connect(f"{path.resolve().as_uri()}?mode=rw", uri=True)) as connection:
            connection.execute("SELECT count(*) FROM sqlite_master")


def holds_a_database(path: Path) -> bool:
    if not path.exists():
        return False
    if path.with_name(f"{path.name}-journal").exists():
        _roll_back_a_killed_writer(path)
    return path.stat().st_size > 0


def check_table(table: str) -> None:
    if table not in _SOURCES:
        raise UnknownTable(f"{table} is not a table; use one of {', '.join(TABLES)}")


def _iso(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _date(text: str | None) -> date | None:
    return None if text is None else date.fromisoformat(text)


def _order(*parts):
    return tuple((part is not None, part) for part in parts)


def _insert(table: str, columns: Sequence[str]) -> str:
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})"


def _members_json(members: Sequence[BreakdownMember]) -> str:
    return json.dumps([{"name": member.name, "tags": list(member.tags)} for member in members])


def _breakdown(name: str, line_item: str, members: str, fiscal_year_from: int | None,
               fiscal_year_to: int | None) -> Breakdown:
    return Breakdown(name, line_item, tuple(BreakdownMember(member["name"], tuple(member["tags"]))
                                            for member in json.loads(members)), fiscal_year_from, fiscal_year_to)


def _readable(columns: Sequence[str], row: tuple) -> dict:
    return {
        column: bool(value) if column in BOOLEAN_COLUMNS and value is not None else value
        for column, value in zip(columns, row)
    }


class SqliteStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        self._connection = _connect(str(path))
        self._depth = 0
        try:
            with _refusing_a_file_that_is_not_a_database(path):
                self._connection.execute("PRAGMA journal_mode=DELETE")
                if self._is_empty():
                    self._create_schema()
                else:
                    self._check_schema_version()
        except BaseException:
            self.close()
            raise

    @classmethod
    def read_only(cls, path: Path) -> "SqliteStore":
        _roll_back_a_killed_writer(path)
        store = cls.__new__(cls)
        store._path = path
        store._connection = _connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        store._depth = 0
        try:
            with _refusing_a_file_that_is_not_a_database(path):
                store._check_schema_version()
        except BaseException:
            store.close()
            raise
        return store

    def _is_empty(self) -> bool:
        [(tables,)] = self._connection.execute("SELECT count(*) FROM sqlite_master").fetchall()
        return tables == 0

    def _has_the_schema_table(self) -> bool:
        cursor = self._connection.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'")
        return cursor.fetchall() == [(1,)]

    def _create_schema(self) -> None:
        schema = resources.files("research_data.store").joinpath("schema.sql").read_text()
        with self.transaction():
            for statement in schema.split(";\n\n"):
                self._connection.execute(statement)
            self._connection.execute(_insert("schema_version", ("version",)), (SCHEMA_VERSION,))

    def _check_schema_version(self) -> None:
        if not self._has_the_schema_table():
            raise NotAResearchDatabase(self._path)
        [(version,)] = self._connection.execute("SELECT version FROM schema_version").fetchall()
        if version != SCHEMA_VERSION:
            raise SchemaMismatch(
                f"this database was written with schema version {version}; this service uses version {SCHEMA_VERSION}")

    def close(self) -> None:
        self._connection.close()

    def compact(self) -> None:
        try:
            self._connection.execute("VACUUM")
        except (DatabaseBusy, sqlite3.Error) as error:
            logger.warning("the database was not compacted (%s); a later write compacts it", error)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth > 0:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        self._connection.execute("BEGIN")
        self._depth = 1
        try:
            yield
        except BaseException:
            self._connection.execute("ROLLBACK")
            raise
        else:
            self._connection.execute("COMMIT")
        finally:
            self._depth = 0

    def _replace(self, table: str, ticker: str, columns: Sequence[str], rows: Iterable[tuple],
                 extra: tuple[str, str] | None = None) -> None:
        with self.transaction():
            if extra is None:
                self._connection.execute(f"DELETE FROM {table} WHERE ticker = ?", (ticker,))
            else:
                self._connection.execute(
                    f"DELETE FROM {table} WHERE ticker = ? AND {extra[0]} = ?", (ticker, extra[1]))
            self._connection.executemany(_insert(table, ("ticker", *columns)), rows)

    def upsert_company(self, company: Company, role: str, collected_at: datetime) -> None:
        with self.transaction():
            self._connection.execute(
                f"{_insert('company', ('ticker', 'role', 'cik', 'name', 'fiscal_year_end', 'collected_at'))} "
                "ON CONFLICT(ticker) DO UPDATE SET "
                "role = excluded.role, cik = excluded.cik, name = excluded.name, "
                "fiscal_year_end = excluded.fiscal_year_end, collected_at = excluded.collected_at",
                (company.ticker, role, company.cik, company.name, company.fiscal_year_end,
                 collected_at.isoformat()))

    def replace_filings(self, ticker: str, filings: Sequence[Filing]) -> None:
        ordered = sorted(filings, key=lambda f: _order(f.filed, f.accession))
        self._replace("filing", ticker, (
            "accession", "form", "filed", "period_end", "primary_document", "items"), [
            (ticker, f.accession, f.form, _iso(f.filed), _iso(f.period_end), f.primary_document, f.items)
            for f in ordered])

    def replace_facts(self, ticker: str, facts: Sequence[Fact]) -> None:
        ordered = sorted(facts, key=lambda f: _order(
            f.concept, f.period.end, f.period.start, f.unit, f.filed, f.accession, f.value))
        self._replace("fact", ticker, (
            "concept", "unit", "period_start", "period_end", "value", "accession", "form", "filed"), [
            (ticker, f.concept, f.unit, _iso(f.period.start), _iso(f.period.end), f.value,
             f.accession, f.form, _iso(f.filed))
            for f in ordered])

    def replace_filed_rows(self, ticker: str, fiscal_year: int, accession: str,
                           rows: Sequence[FiledRow]) -> None:
        ordered = sorted(rows, key=lambda r: _order(r.statement, r.position, r.period.end, r.period.start))
        self._replace("filed_row", ticker, (
            "fiscal_year", "accession", "statement", "position", "depth", "concept", "label", "is_total",
            "period_start", "period_end", "value", "negated", "unit"), [
            (ticker, fiscal_year, accession, r.statement, r.position, r.depth, r.concept, r.label,
             int(r.is_total), _iso(r.period.start), _iso(r.period.end), r.value, int(r.negated), r.unit)
            for r in ordered], extra=("accession", accession))

    def replace_segments(self, ticker: str, accession: str, figures: Sequence[SegmentFigure]) -> None:
        ordered = sorted(figures, key=lambda f: _order(
            f.concept, f.dimensions, f.period.end, f.period.start))
        self._replace("segment_figure", ticker, (
            "accession", "concept", "concept_label", "dimensions", "member_labels", "period_start", "period_end",
            "value"), [
            (ticker, accession, f.concept, f.concept_label,
             json.dumps([list(d) for d in f.dimensions]), LABEL_SEPARATOR.join(f.member_labels),
             _iso(f.period.start), _iso(f.period.end), f.value)
            for f in ordered], extra=("accession", accession))

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None:
        ordered = sorted((statement, child, parent)
                         for statement, by_child in parents.items() for child, parent in by_child.items())
        self._replace("calculation_parent", ticker, (
            "accession", "statement", "concept", "parent"), [
            (ticker, accession, statement, child, parent) for statement, child, parent in ordered],
            extra=("accession", accession))

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]:
        cursor = self._connection.execute(
            "SELECT concept, parent FROM calculation_parent WHERE ticker = ? AND accession = ? AND statement = ?",
            (ticker, accession, statement))
        return dict(cursor.fetchall())

    def prune_filed(self, ticker: str, keep_accessions: Collection[str]) -> None:
        keep = sorted(keep_accessions)
        placeholders = ", ".join("?" for _ in keep)
        with self.transaction():
            for table in ("filed_row", "segment_figure", "calculation_parent"):
                self._connection.execute(
                    f"DELETE FROM {table} WHERE ticker = ? AND accession NOT IN ({placeholders})", (ticker, *keep))

    def replace_values(self, ticker: str, values: Sequence[LineItemValue]) -> None:
        ordered = sorted(values, key=lambda v: _order(
            v.period_type, v.fiscal_year, v.fiscal_quarter, v.line_item))
        self._replace("line_item_value", ticker, (
            "line_item", "statement", "period_type", "fiscal_year", "fiscal_quarter", "period_end", "value", "status",
            "expression", "detail"), [
            (ticker, v.line_item, REGISTRY[v.line_item].statement, v.period_type, v.fiscal_year,
             v.fiscal_quarter, _iso(v.period_end), v.value, v.status, v.expression, v.detail)
            for v in ordered])

    def replace_metrics(self, ticker: str, metrics: Sequence[MetricValue]) -> None:
        ordered = sorted(metrics, key=lambda m: _order(
            m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter))
        self._replace("metric_value", ticker, (
            "metric", "period_type", "fiscal_year", "fiscal_quarter", "value", "inputs", "inputs_not_reported"), [
            (ticker, m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter, m.value, ",".join(m.inputs),
             ",".join(m.inputs_not_reported))
            for m in ordered])

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None:
        ordered = sorted(checks, key=lambda c: _order(c.name, c.fiscal_year, c.status, c.detail))
        self._replace("check_result", ticker, (
            "name", "fiscal_year", "status", "detail"), [
            (ticker, c.name, c.fiscal_year, c.status, c.detail) for c in ordered])

    def mappings(self, ticker: str) -> list[LineItemMapping]:
        cursor = self._connection.execute(
            "SELECT line_item, expression, fiscal_year_from, fiscal_year_to, origin "
            "FROM mapping WHERE ticker = ? ORDER BY id", (ticker,))
        return [LineItemMapping(*row) for row in cursor]

    def add_mapping(self, ticker: str, mapping: LineItemMapping) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                "SELECT id, line_item, expression, fiscal_year_from, fiscal_year_to, origin "
                "FROM mapping WHERE ticker = ? AND line_item = ?", (ticker, mapping.line_item))
            overlapping = {row[0]: saved for row in cursor if (saved := LineItemMapping(*row[1:])).overlaps(mapping)}
            remains = [remain for saved in overlapping.values() for remain in saved.without_years_of(mapping)]
            self._connection.executemany("DELETE FROM mapping WHERE id = ?", [(i,) for i in overlapping])
            self._connection.executemany(
                _insert("mapping", ("ticker", "line_item", "expression", "fiscal_year_from", "fiscal_year_to", "origin")),
                [(ticker, m.line_item, m.expression, m.fiscal_year_from, m.fiscal_year_to, m.origin)
                 for m in [*remains, mapping]])

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]:
        cursor = self._connection.execute(
            "SELECT line_item, fiscal_year_from, fiscal_year_to "
            "FROM not_reported_declaration WHERE ticker = ? ORDER BY rowid", (ticker,))
        return [NotReportedDeclaration(*row) for row in cursor]

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None:
        with self.transaction():
            self._connection.execute(
                "INSERT OR IGNORE INTO not_reported_declaration (ticker, line_item, fiscal_year_from, fiscal_year_to) "
                "VALUES (?, ?, ?, ?)",
                (ticker, declaration.line_item, declaration.fiscal_year_from, declaration.fiscal_year_to))

    def breakdowns(self, ticker: str) -> list[Breakdown]:
        cursor = self._connection.execute(
            "SELECT name, line_item, members, fiscal_year_from, fiscal_year_to "
            "FROM breakdown WHERE ticker = ? ORDER BY id", (ticker,))
        return [_breakdown(*row) for row in cursor]

    def add_breakdown(self, ticker: str, breakdown: Breakdown) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                "SELECT id, name, line_item, members, fiscal_year_from, fiscal_year_to "
                "FROM breakdown WHERE ticker = ? AND name = ?", (ticker, breakdown.name))
            overlapping = {row[0]: saved for row in cursor if (saved := _breakdown(*row[1:])).overlaps(breakdown)}
            remains = [remain for saved in overlapping.values() for remain in saved.without_years_of(breakdown)]
            self._connection.executemany("DELETE FROM breakdown WHERE id = ?", [(i,) for i in overlapping])
            self._connection.executemany(
                _insert("breakdown", ("ticker", "name", "line_item", "members", "fiscal_year_from", "fiscal_year_to")),
                [(ticker, b.name, b.line_item, _members_json(b.members), b.fiscal_year_from, b.fiscal_year_to)
                 for b in [*remains, breakdown]])

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None:
        ordered = sorted(figures, key=lambda f: _order(f.breakdown, f.fiscal_year, f.position))
        self._replace("breakdown_figure", ticker, (
            "breakdown", "member", "position", "fiscal_year", "period_end", "value", "share_pct", "growth_pct"), [
            (ticker, f.breakdown, f.member, f.position, f.fiscal_year, _iso(f.period_end), f.value, f.share_pct,
             f.growth_pct)
            for f in ordered])

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None:
        ordered = sorted(rows, key=lambda r: _order(r.date, r.insider, r.code, r.shares, r.price, r.accession))
        self._replace("insider_transaction", ticker, (
            "accession", "form", "insider", "role", "date", "code", "direction", "shares", "price", "open_market"), [
            (ticker, r.accession, r.form, r.insider, r.role, _iso(r.date), r.code, r.direction, r.shares, r.price,
             int(r.open_market))
            for r in ordered])

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None:
        with self.transaction():
            self._connection.execute("DELETE FROM document WHERE ticker = ? AND path = ?", (ticker, path))
            self._connection.execute(
                _insert("document", ("ticker", "kind", "accession", "period_end", "path", "url", "saved_at")),
                (ticker, kind, accession, _iso(period_end), path, url, _iso(saved_at)))

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None:
        with self.transaction():
            self._connection.execute(
                "DELETE FROM text_figure WHERE ticker = ? AND name = ? AND period = ?",
                (ticker, figure.name, figure.period))
            self._connection.execute(
                _insert("text_figure", ("ticker", "name", "period", "value", "unit", "document", "passage",
                                        "passage_sha256", "source_url", "saved_at")),
                (ticker, figure.name, figure.period, figure.value, figure.unit, figure.document, figure.passage,
                 figure.passage_sha256, figure.source_url, figure.saved_at))

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None:
        with self.transaction():
            self._connection.execute(
                "INSERT OR REPLACE INTO price (ticker, as_of, close, source) VALUES (?, ?, ?, ?)",
                (ticker, _iso(as_of), close, source))

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None:
        ordered = sorted(splits, key=lambda s: _order(s.date, s.ratio))
        self._replace("split", ticker, ("date", "ratio"), [
            (ticker, _iso(s.date), s.ratio) for s in ordered])

    def rows(self, table: str, ticker: str | None = None, /, **filters) -> list[dict]:
        check_table(table)
        source, order = _SOURCES[table]
        columns = [row[1] for row in self._connection.execute(f"PRAGMA table_info({source})")]
        conditions = [*filters.items(), *([("ticker", ticker)] if ticker is not None else [])]
        unknown = [name for name, _ in conditions if name not in columns]
        if unknown:
            raise UnknownColumn(f"{table} has no column {unknown[0]}")
        where = " AND ".join(
            f"{name} IS NULL" if value is None else f"{name} = ?" for name, value in conditions)
        sql = f"SELECT * FROM {source}"
        if where:
            sql += f" WHERE {where}"
        sql += " ORDER BY " + ", ".join(order)
        cursor = self._connection.execute(sql, tuple(value for _, value in conditions if value is not None))
        return [_readable(columns, row) for row in cursor]
