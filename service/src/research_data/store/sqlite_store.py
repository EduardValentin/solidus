import json
import logging
import sqlite3
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import fields
from datetime import date, datetime
from importlib import resources
from pathlib import Path

from research_data.domain.line_items import REGISTRY
from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    BreakdownMember,
    CheckResult,
    CollectedCompany,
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
    PROJECTION_CASES,
    ProjectionAssumptions,
    ProjectionBase,
    ProjectionCase,
    ProjectionYear,
    SavedDocument,
    SegmentFigure,
    Split,
    TextFigure,
)
from research_data.usecases.errors import (
    DatabaseBusy,
    NotAResearchDatabase,
    SchemaMismatch,
    UnknownColumn,
    UnknownTable,
)

SCHEMA_VERSION = 3
LOCK_TIMEOUT_SECONDS = 5.0
PRIMARY_RESULT_CODE = 0xFF
NOT_A_DATABASE_CODES = (sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT)
ASSUMPTION_COLUMNS = tuple(field.name for field in fields(ProjectionAssumptions))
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
    "projections": ("projection_case", ("ticker", "scenario")),
    "projection_years": ("projection_year", ("ticker", "scenario", "year_offset")),
}
TABLES = tuple(_SOURCES)
VALUE_VIEWS = ("income_statement", "balance_sheet", "cash_flow", "quarters")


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
            raise NotAResearchDatabase(path.as_posix()) from error
        raise


def _schema_statements() -> list[str]:
    return resources.files("research_data.store").joinpath("schema.sql").read_text().split(";\n\n")


def _statements_creating_the_projection_tables() -> list[str]:
    return [statement for statement in _schema_statements() if "projection" in statement]


MIGRATIONS = {2: _statements_creating_the_projection_tables}


def _stored_version(connection: sqlite3.Connection) -> int | None:
    has_the_schema_table = connection.execute(
        "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'").fetchall()
    if has_the_schema_table != [(1,)]:
        return None
    [(version,)] = connection.execute("SELECT version FROM schema_version").fetchall()
    return version


def _migrate_to_the_current_version(connection: sqlite3.Connection) -> None:
    if _stored_version(connection) not in MIGRATIONS:
        return
    connection.execute("BEGIN IMMEDIATE")
    try:
        version = _stored_version(connection)
        if version in MIGRATIONS:
            for statement in MIGRATIONS[version]():
                connection.execute(statement)
            connection.execute("UPDATE schema_version SET version = ?", (version + 1,))
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


def _roll_back_a_killed_writer_and_migrate(path: Path) -> None:
    with _refusing_a_file_that_is_not_a_database(path):
        with closing(_connect(f"{path.resolve().as_uri()}?mode=rw", uri=True)) as connection:
            _migrate_to_the_current_version(connection)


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


def _rows_to_replace[T](saved: Sequence[tuple[int, T]], wanted: Sequence[T]) -> tuple[list[int], list[T]]:
    carried, fresh = list(wanted[:-1]), list(wanted[-1:])
    stale_ids = []
    for row_id, record in saved:
        if record in carried:
            carried.remove(record)
        else:
            stale_ids.append(row_id)
    return stale_ids, [*carried, *fresh]


def _members_json(members: Sequence[BreakdownMember]) -> str:
    return json.dumps([{"name": member.name, "tags": list(member.tags)} for member in members])


def _breakdown(name: str, line_item: str, members: str, fiscal_year_from: int | None,
               fiscal_year_to: int | None) -> Breakdown:
    return Breakdown(name, line_item, tuple(BreakdownMember(member["name"], tuple(member["tags"]))
                                            for member in json.loads(members)), fiscal_year_from, fiscal_year_to)


def _filed_row(row: dict) -> FiledRow:
    return FiledRow(row["statement"], row["position"], row["depth"], row["concept"], row["label"], row["is_total"],
                    Period(_date(row["period_start"]), date.fromisoformat(row["period_end"])), row["value"],
                    row["negated"], row["unit"])


def _line_item_value(row: dict) -> LineItemValue:
    return LineItemValue(row["line_item"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"],
                         date.fromisoformat(row["period_end"]), row["value"], row["status"], row["expression"],
                         row["detail"])


def _metric_value(row: dict) -> MetricValue:
    return MetricValue(row["metric"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"], row["value"],
                       tuple(filter(None, row["inputs"].split(","))),
                       tuple(filter(None, row["inputs_not_reported"].split(","))))


def _breakdown_figure(row: dict) -> BreakdownFigure:
    return BreakdownFigure(row["breakdown"], row["member"], row["position"], row["fiscal_year"],
                           date.fromisoformat(row["period_end"]), row["value"], row["share_pct"], row["growth_pct"])


def _insider_transaction(row: dict) -> InsiderTransaction:
    return InsiderTransaction(row["insider"], row["role"], date.fromisoformat(row["date"]), row["code"],
                              row["direction"], row["shares"], row["price"], row["open_market"], row["accession"],
                              row["form"])


def _filing(row: dict) -> Filing:
    return Filing(row["accession"], row["form"], date.fromisoformat(row["filed"]), _date(row["period_end"]),
                  row["primary_document"], row["items"])


def _collected_company(row: dict) -> CollectedCompany:
    return CollectedCompany(Company(row["ticker"], row["cik"], row["name"], row["fiscal_year_end"]), row["role"],
                            datetime.fromisoformat(row["collected_at"]))


def _text_figure(row: dict) -> TextFigure:
    return TextFigure(row["name"], row["period"], row["value"], row["unit"], row["document"], row["passage"],
                      row["passage_sha256"], row["source_url"], row["saved_at"])


def _saved_document(row: dict) -> SavedDocument:
    saved_at = row["saved_at"]
    return SavedDocument(row["kind"], row["url"], None if saved_at is None else datetime.fromisoformat(saved_at))


def _projection_year(row: dict) -> ProjectionYear:
    return ProjectionYear(row["fiscal_year"], row["revenue"], row["diluted_shares"], row["revenue_growth_pct"],
                          row["net_margin_pct"], row["net_income"], row["fcf_margin_pct"], row["fcf"], row["eps"],
                          row["dividend_per_share"])


def _projection_case(row: dict, years: Sequence[dict]) -> ProjectionCase:
    ordered = [_projection_year(year) for year in sorted(years, key=lambda year: year["year_offset"])]
    assumptions = ProjectionAssumptions(*(row[name] for name in ASSUMPTION_COLUMNS))
    base = ProjectionBase(ordered[0], row["price"], date.fromisoformat(row["price_as_of"]))
    return ProjectionCase(row["scenario"], row["stage"], assumptions, base, tuple(ordered[1:]),
                          row["dividends_per_share_total"], row["share_price_year5"], row["yearly_return_pct"],
                          datetime.fromisoformat(row["computed_at"]))


def _projection_year_row(ticker: str, case: str, *, year_offset: int, year: ProjectionYear) -> tuple:
    return (ticker, case, year_offset, year.fiscal_year, year.revenue, year.diluted_shares, year.revenue_growth_pct,
            year.net_margin_pct, year.net_income, year.fcf_margin_pct, year.fcf, year.eps, year.dividend_per_share)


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
                    _migrate_to_the_current_version(self._connection)
                    self._check_schema_version()
        except BaseException:
            self.close()
            raise

    @classmethod
    def read_only(cls, path: Path) -> "SqliteStore":
        _roll_back_a_killed_writer_and_migrate(path)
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
        with self._uncompacted_transaction():
            for statement in _schema_statements():
                self._connection.execute(statement)
            self._connection.execute(_insert("schema_version", ("version",)), (SCHEMA_VERSION,))

    def _check_schema_version(self) -> None:
        if not self._has_the_schema_table():
            raise NotAResearchDatabase(self._path.as_posix())
        [(version,)] = self._connection.execute("SELECT version FROM schema_version").fetchall()
        if version != SCHEMA_VERSION:
            reason = f"this database was written with schema version {version}; this service uses version {SCHEMA_VERSION}"
            raise SchemaMismatch(f"{reason}; rebuild the image with docker compose build"
                                 if version > SCHEMA_VERSION else reason)

    def close(self) -> None:
        self._connection.close()

    def _compact(self) -> None:
        try:
            self._connection.execute("VACUUM")
        except (DatabaseBusy, sqlite3.Error) as error:
            logger.warning("the database was not compacted (%s); a later write compacts it", error)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        nested = self._depth > 0
        changes_before = self._connection.total_changes
        with self._uncompacted_transaction():
            yield
        if not nested and self._connection.total_changes != changes_before:
            self._compact()

    @contextmanager
    def _uncompacted_transaction(self) -> Iterator[None]:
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

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                "SELECT id, line_item, expression, fiscal_year_from, fiscal_year_to, origin "
                "FROM mapping WHERE ticker = ? AND line_item = ? ORDER BY id", (ticker, line_item))
            saved = [(row[0], LineItemMapping(*row[1:])) for row in cursor]
            stale_ids, to_insert = _rows_to_replace(saved, mappings)
            self._connection.executemany("DELETE FROM mapping WHERE id = ?", [(i,) for i in stale_ids])
            self._connection.executemany(
                _insert("mapping", ("ticker", "line_item", "expression", "fiscal_year_from", "fiscal_year_to", "origin")),
                [(ticker, m.line_item, m.expression, m.fiscal_year_from, m.fiscal_year_to, m.origin) for m in to_insert])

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

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                "SELECT id, name, line_item, members, fiscal_year_from, fiscal_year_to "
                "FROM breakdown WHERE ticker = ? AND name = ? ORDER BY id", (ticker, name))
            stale_ids, to_insert = _rows_to_replace([(row[0], _breakdown(*row[1:])) for row in cursor], breakdowns)
            self._connection.executemany("DELETE FROM breakdown WHERE id = ?", [(i,) for i in stale_ids])
            self._connection.executemany(
                _insert("breakdown", ("ticker", "name", "line_item", "members", "fiscal_year_from", "fiscal_year_to")),
                [(ticker, b.name, b.line_item, _members_json(b.members), b.fiscal_year_from, b.fiscal_year_to)
                 for b in to_insert])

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

    def replace_projection_case(self, ticker: str, case: ProjectionCase) -> None:
        assumptions = case.assumptions
        with self.transaction():
            for table in ("projection_case", "projection_year"):
                self._connection.execute(
                    f"DELETE FROM {table} WHERE ticker = ? AND scenario = ?", (ticker, case.case))
            self._connection.execute(
                _insert("projection_case", ("ticker", "scenario", "stage", *ASSUMPTION_COLUMNS, "base_fiscal_year",
                                           "price", "price_as_of", "dividends_per_share_total", "share_price_year5",
                                           "yearly_return_pct", "computed_at")),
                (ticker, case.case, case.stage, *(getattr(assumptions, name) for name in ASSUMPTION_COLUMNS),
                 case.base.year.fiscal_year, case.base.price, _iso(case.base.price_as_of),
                 case.dividends_per_share_total, case.share_price_year5, case.yearly_return_pct,
                 case.computed_at.isoformat()))
            self._connection.executemany(
                _insert("projection_year", ("ticker", "scenario", "year_offset", "fiscal_year", "revenue",
                                              "diluted_shares", "revenue_growth_pct", "net_margin_pct", "net_income",
                                              "fcf_margin_pct", "fcf", "eps", "dividend_per_share")),
                [_projection_year_row(ticker, case.case, year_offset=offset, year=year)
                 for offset, year in enumerate((case.base.year, *case.years))])

    def companies(self) -> list[CollectedCompany]:
        return [_collected_company(row) for row in self.rows("companies")]

    def line_item_values(self, ticker: str, fiscal_year: int | None = None) -> list[LineItemValue]:
        filters = {} if fiscal_year is None else {"fiscal_year": fiscal_year}
        return [_line_item_value(row) for view in VALUE_VIEWS for row in self.rows(view, ticker, **filters)]

    def metrics(self, ticker: str) -> list[MetricValue]:
        return [_metric_value(row) for row in self.rows("metrics", ticker)]

    def filings(self, ticker: str) -> list[Filing]:
        return [_filing(row) for row in self.rows("filings", ticker)]

    def filed_rows_by_accession(self, ticker: str, statement: str, fiscal_year: int,
                                period_end: date) -> dict[str, list[FiledRow]]:
        rows = self.rows("filed_statement", ticker, fiscal_year=fiscal_year, statement=statement,
                         period_end=_iso(period_end))
        by_accession: dict[str, list[FiledRow]] = {}
        for row in rows:
            by_accession.setdefault(row["accession"], []).append(_filed_row(row))
        return by_accession

    def filed_rows(self, ticker: str, accession: str, statement: str) -> list[FiledRow]:
        return [_filed_row(row) for row in self.rows("filed_statement", ticker, accession=accession,
                                                     statement=statement)]

    def labels(self, ticker: str) -> dict[str, str]:
        rows = sorted(self.rows("filed_statement", ticker), key=lambda row: row["fiscal_year"])
        return {row["concept"]: row["label"] for row in rows}

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]:
        return [_breakdown_figure(row) for row in self.rows("breakdown_figures", ticker)]

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]:
        return [_insider_transaction(row) for row in self.rows("insider_transactions", ticker)]

    def text_figures(self) -> list[TextFigure]:
        return [_text_figure(row) for row in self.rows("text_figures")]

    def documents_at(self, path: str) -> list[SavedDocument]:
        return [_saved_document(row) for row in self.rows("documents", path=path)]

    def projection_cases(self, ticker: str) -> list[ProjectionCase]:
        years = self.rows("projection_years", ticker)
        cases = [_projection_case(row, [year for year in years if year["scenario"] == row["scenario"]])
                 for row in self.rows("projections", ticker)]
        return sorted(cases, key=lambda case: PROJECTION_CASES.index(case.case))

    def price(self, ticker: str) -> PriceQuote | None:
        return next((PriceQuote(date.fromisoformat(row["as_of"]), row["close"], row["source"])
                     for row in self.rows("price", ticker)), None)

    def splits(self, ticker: str) -> list[Split]:
        return [Split(date.fromisoformat(row["date"]), row["ratio"]) for row in self.rows("splits", ticker)]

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
