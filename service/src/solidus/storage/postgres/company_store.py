from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime
from types import MappingProxyType

from psycopg import errors, sql
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.kernel.facade import (
    ANNUAL_SPAN_MAX_DAYS,
    ANNUAL_SPAN_MIN_DAYS,
    Breakdown,
    BreakdownExample,
    BreakdownFigure,
    BreakdownMember,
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
    Period,
    PriceQuote,
    REGISTRY,
    reusable_mapping,
    SavedDocument,
    SegmentFigure,
    Split,
    StoredDocument,
    TextFigure,
    YearEndChange,
)
from solidus.storage.postgres.company_lock import lock_company
from solidus.storage.postgres.connection import ConnectionSource
from solidus.collection.ports.facade import check_columns, readable_table

RELATIONS: Mapping[str, str] = MappingProxyType({
    "companies": "company",
    "peer_links": "peer_link",
    "income_statement": "income_statement",
    "balance_sheet": "balance_sheet",
    "cash_flow": "cash_flow",
    "quarters": "quarters",
    "metrics": "metric_value",
    "segments": "segment_figure",
    "filed_statement": "filed_row",
    "mappings": "mapping",
    "declarations": "not_reported_declaration",
    "no_breakdown_declarations": "no_breakdown_declaration",
    "breakdowns": "breakdown",
    "breakdown_figures": "breakdown_figure",
    "checks": "check_result",
    "insider_transactions": "insider_transaction",
    "documents": "document",
    "text_figures": "text_figure",
    "price": "price",
    "price_history": "price_history",
    "year_end_changes": "year_end_change",
    "filings": "filing",
    "facts": "fact",
    "splits": "split",
})
UNNUMBERED = frozenset({"company", "peer_link", "no_breakdown_declaration", "price", "price_history", "year_end_change"})
UNREADABLE_FILTER_VALUE = (
    errors.InvalidTextRepresentation,
    errors.InvalidDatetimeFormat,
    errors.DatetimeFieldOverflow,
    errors.NumericValueOutOfRange,
)
VALUE_VIEWS = ("income_statement", "balance_sheet", "cash_flow", "quarters")
LABEL_SEPARATOR = " | "
READ_ONLY_SNAPSHOT = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"


@dataclass(frozen=True)
class _ReplacedRows:
    table: str
    ticker: str
    accession: str | None = None


def _order(*parts):
    return tuple((part is not None, part) for part in parts)


def _insert(table: str, columns: Sequence[str]) -> str:
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('%s' for _ in columns)})"


def _rows_to_replace[T](saved: Sequence[tuple[int, T]], wanted: Sequence[T]) -> tuple[list[int], list[T]]:
    carried, fresh = list(wanted[:-1]), list(wanted[-1:])
    stale_ids = []
    for row_id, record in saved:
        if record in carried:
            carried.remove(record)
        else:
            stale_ids.append(row_id)
    return stale_ids, [*carried, *fresh]


def _moment(value: datetime | None) -> datetime | None:
    if value is not None and value.utcoffset() is None:
        raise ValueError("a stored moment must carry a time zone")
    return value


def _filter_text(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _plain(value: object) -> object:
    return value.isoformat() if isinstance(value, date) else value


def _select(table: str, ticker: str | None, filters: Mapping[str, object]) -> tuple[str, list[str]]:
    readable = readable_table(table)
    check_columns(table, filters)
    relation = RELATIONS[table]
    conditions = [*filters.items(), *([("ticker", ticker)] if ticker is not None else [])]
    where = " AND ".join(f"{name} IS NULL" if value is None else f"{name} = %s" for name, value in conditions)
    order = [f"{column} NULLS FIRST" for column in readable.order]
    if relation not in UNNUMBERED:
        order.append("id")
    query = f"SELECT {', '.join(readable.columns)} FROM {relation}"
    if where:
        query += f" WHERE {where}"
    query += f" ORDER BY {', '.join(order)}"
    return query, [_filter_text(value) for _, value in conditions if value is not None]


def _breakdown(row: dict) -> Breakdown:
    members = tuple(BreakdownMember(member["name"], tuple(member["tags"])) for member in row["members"])
    return Breakdown(row["name"], row["line_item"], members, row["fiscal_year_from"], row["fiscal_year_to"],
                     row["company_only"])


def _members_json(members: Iterable[BreakdownMember]) -> Jsonb:
    return Jsonb([{"name": member.name, "tags": list(member.tags)} for member in members])


def _filed_row(row: dict) -> FiledRow:
    return FiledRow(row["statement"], row["position"], row["depth"], row["concept"], row["label"], row["is_total"],
                    Period(row["period_start"], row["period_end"]), row["value"], row["negated"], row["unit"])


def _line_item_value(row: dict) -> LineItemValue:
    return LineItemValue(row["line_item"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"],
                         row["period_end"], row["value"], row["status"], row["expression"], row["detail"])


def _names(joined: str) -> tuple[str, ...]:
    return tuple(filter(None, joined.split(",")))


def _metric_value(row: dict) -> MetricValue:
    return MetricValue(row["metric"], row["period_type"], row["fiscal_year"], row["fiscal_quarter"], row["value"],
                       _names(row["inputs"]), _names(row["inputs_not_reported"]))


def _breakdown_figure(row: dict) -> BreakdownFigure:
    return BreakdownFigure(row["breakdown"], row["member"], row["position"], row["fiscal_year"], row["period_end"],
                           row["value"], row["share_pct"], row["growth_pct"])


def _insider_transaction(row: dict) -> InsiderTransaction:
    return InsiderTransaction(row["insider"], row["role"], row["date"], row["code"], row["direction"], row["shares"],
                              row["price"], row["open_market"], row["accession"], row["form"])


def _filing(row: dict) -> Filing:
    return Filing(row["accession"], row["form"], row["filed"], row["period_end"], row["primary_document"],
                  row["items"])


def _company(row: dict) -> Company:
    return Company(row["ticker"], row["cik"], row["name"], row["fiscal_year_end"], row["sic"])


def _collected_company(row: dict) -> CollectedCompany:
    return CollectedCompany(_company(row), row["collected_at"])


def _known_company(row: dict) -> KnownCompany:
    return KnownCompany(_company(row), row["favourite"], row["collected_at"], row["loaded_at"], row["refreshed_at"])


def _text_figure(row: dict) -> TextFigure:
    saved_at = row["saved_at"]
    return TextFigure(row["name"], row["period"], row["value"], row["unit"], row["document"], row["passage"],
                      row["passage_sha256"], row["source_url"], None if saved_at is None else saved_at.isoformat())


def _saved_document(row: dict) -> SavedDocument:
    return SavedDocument(row["kind"], row["url"], row["saved_at"])


class PostgresReader:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections
        self._connection = connections.checkout()
        self._depth = 0

    def close(self) -> None:
        self._connections.give_back(self._connection)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._depth > 0:
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
            return
        was_idle = self._connection.info.transaction_status == TransactionStatus.IDLE
        with self._connection.transaction():
            if was_idle:
                self._begin()
            self._depth = 1
            try:
                yield
            finally:
                self._depth = 0

    def _begin(self) -> None:
        self._connection.execute(READ_ONLY_SNAPSHOT)

    def _fetch(self, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]:
        query, parameters = _select(table, ticker, filters)
        try:
            with self._connection.transaction(), self._connection.cursor(row_factory=dict_row) as cursor:
                return cursor.execute(query, parameters).fetchall()
        except UNREADABLE_FILTER_VALUE:
            if any(value is not None for value in filters.values()):
                return []
            raise

    def rows(self, table: str, ticker: str | None = None, /, **filters) -> list[dict]:
        return [{column: _plain(value) for column, value in row.items()}
                for row in self._fetch(table, ticker, filters)]

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]:
        cursor = self._connection.execute(
            "SELECT concept, parent FROM calculation_parent WHERE ticker = %s AND accession = %s AND statement = %s "
            "ORDER BY id", (ticker, accession, statement))
        return dict(cursor.fetchall())

    def breakdown_examples(self, ticker: str) -> set[BreakdownExample]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT DISTINCT name, line_item, members, fiscal_year_from, fiscal_year_to, company_only
                FROM breakdown b WHERE NOT company_only AND ticker <> %s AND EXISTS (
                    SELECT 1 FROM breakdown_figure f WHERE f.ticker = b.ticker AND f.breakdown = b.name
                        AND (b.fiscal_year_from IS NULL OR f.fiscal_year >= b.fiscal_year_from)
                        AND (b.fiscal_year_to IS NULL OR f.fiscal_year <= b.fiscal_year_to)
                        AND f.value IS NOT NULL)
                """, (ticker,))
            return {example for row in cursor if (example := BreakdownExample.from_breakdown(_breakdown(row)))}

    def mapping_examples(self, ticker: str) -> set[MappingExample]:
        rows = self._connection.execute("""
            SELECT DISTINCT m.line_item, r.concept, r.label, r.unit, r.negated, r.is_total,
                r.statement = 'note'
            FROM mapping m
            JOIN line_item_value v ON v.ticker = m.ticker AND v.line_item = m.line_item
                AND v.expression = m.expression AND v.period_type = 'FY' AND v.status = 'resolved'
                AND (m.fiscal_year_from IS NULL OR v.fiscal_year >= m.fiscal_year_from)
                AND (m.fiscal_year_to IS NULL OR v.fiscal_year <= m.fiscal_year_to)
            JOIN filed_row r ON r.ticker = v.ticker AND (
                (m.origin = 'agent' AND r.statement = v.statement)
                OR (m.origin = 'agent_note' AND v.statement = 'balance' AND r.statement = 'note'))
                AND r.fiscal_year = v.fiscal_year AND r.period_end = v.period_end
                AND r.concept = m.expression AND r.value = v.value
            WHERE NOT m.company_only AND m.ticker <> %s AND r.unit IS NOT NULL AND r.value <> 0
                AND ((r.statement IN ('balance', 'note') AND r.period_start IS NULL)
                    OR (r.statement NOT IN ('balance', 'note') AND r.period_end - r.period_start BETWEEN %s AND %s))
            """, (ticker, ANNUAL_SPAN_MIN_DAYS, ANNUAL_SPAN_MAX_DAYS))
        return {example for row in rows if reusable_mapping(example := MappingExample(*row))}

    def mappings(self, ticker: str) -> list[LineItemMapping]:
        cursor = self._connection.execute(
            "SELECT line_item, expression, fiscal_year_from, fiscal_year_to, origin, company_only "
            "FROM mapping WHERE ticker = %s ORDER BY id", (ticker,))
        return [LineItemMapping(*row) for row in cursor]

    def gap_evidence(self, ticker: str) -> list[GapEvidence]:
        rows = self._connection.execute(
            "SELECT evidence FROM gap_evidence WHERE ticker = %s ORDER BY fiscal_year DESC, line_item", (ticker,))
        return [GapEvidence(**row[0]) for row in rows]

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]:
        cursor = self._connection.execute(
            "SELECT line_item, fiscal_year_from, fiscal_year_to "
            "FROM not_reported_declaration WHERE ticker = %s ORDER BY id", (ticker,))
        return [NotReportedDeclaration(*row) for row in cursor]

    def no_breakdown_declarations(self, ticker: str) -> list[str]:
        cursor = self._connection.execute(
            "SELECT name FROM no_breakdown_declaration WHERE ticker = %s ORDER BY name", (ticker,))
        return [name for (name,) in cursor]

    def breakdowns(self, ticker: str) -> list[Breakdown]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("SELECT name, line_item, members, fiscal_year_from, fiscal_year_to, company_only "
                           "FROM breakdown WHERE ticker = %s ORDER BY id", (ticker,))
            return [_breakdown(row) for row in cursor]

    def peers(self, ticker: str) -> list[str]:
        cursor = self._connection.execute("SELECT peer FROM peer_link WHERE ticker = %s ORDER BY peer", (ticker,))
        return [peer for (peer,) in cursor]

    def companies(self) -> list[CollectedCompany]:
        return [_collected_company(row) for row in self._fetch("companies", None, {})
                if row["collected_at"] is not None]

    def known_companies(self) -> list[KnownCompany]:
        return [_known_company(row) for row in self._fetch("companies", None, {})]

    def known_company(self, ticker: str) -> KnownCompany | None:
        return next((_known_company(row) for row in self._fetch("companies", ticker, {})), None)

    def line_item_values(self, ticker: str, fiscal_year: int | None = None) -> list[LineItemValue]:
        filters = {} if fiscal_year is None else {"fiscal_year": fiscal_year}
        return [_line_item_value(row) for view in VALUE_VIEWS for row in self._fetch(view, ticker, filters)]

    def metrics(self, ticker: str) -> list[MetricValue]:
        return [_metric_value(row) for row in self._fetch("metrics", ticker, {})]

    def year_end_changes(self, ticker: str) -> list[YearEndChange]:
        return [YearEndChange(row["year_before"], row["ended"], row["year_after"], row["started"],
                              row["ended_after"])
                for row in self._fetch("year_end_changes", ticker, {})]

    def filings(self, ticker: str) -> list[Filing]:
        return [_filing(row) for row in self._fetch("filings", ticker, {})]

    def filed_rows_by_accession(self, ticker: str, statement: str, fiscal_year: int,
                                period_end: date) -> dict[str, list[FiledRow]]:
        rows = self._fetch("filed_statement", ticker,
                           {"fiscal_year": fiscal_year, "statement": statement, "period_end": period_end})
        by_accession: dict[str, list[FiledRow]] = {}
        for row in rows:
            by_accession.setdefault(row["accession"], []).append(_filed_row(row))
        return by_accession

    def filed_rows(self, ticker: str, accession: str, statement: str) -> list[FiledRow]:
        return [_filed_row(row)
                for row in self._fetch("filed_statement", ticker, {"accession": accession, "statement": statement})]

    def segments(self, ticker: str, accession: str) -> list[SegmentFigure]:
        return [SegmentFigure(row["concept"], row["concept_label"], tuple(tuple(d) for d in row["dimensions"]),
                              Period(row["period_start"], row["period_end"]), row["value"])
                for row in self._fetch("segments", ticker, {"accession": accession})]

    def labels(self, ticker: str) -> dict[str, str]:
        rows = sorted(self._fetch("filed_statement", ticker, {}), key=lambda row: row["fiscal_year"])
        return {row["concept"]: row["label"] for row in rows}

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]:
        return [_breakdown_figure(row) for row in self._fetch("breakdown_figures", ticker, {})]

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]:
        return [_insider_transaction(row) for row in self._fetch("insider_transactions", ticker, {})]

    def text_figures(self, ticker: str) -> list[TextFigure]:
        return [_text_figure(row) for row in self._fetch("text_figures", ticker, {})]

    def documents_at(self, path: str) -> list[SavedDocument]:
        return [_saved_document(row) for row in self._fetch("documents", None, {"path": path})]

    def documents(self, ticker: str) -> list[StoredDocument]:
        cursor = self._connection.execute(
            "SELECT kind, period_end, path, url, saved_at, accession FROM document WHERE ticker = %s "
            "ORDER BY period_end DESC NULLS LAST, path", (ticker,))
        return [StoredDocument(*row) for row in cursor]

    def annual_shares(self, ticker: str) -> list[LineItemValue]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("""
                SELECT * FROM line_item_value
                WHERE ticker = %s AND line_item = 'shares_outstanding' AND period_type = 'FY'
                """, (ticker,))
            return [_line_item_value(row) for row in cursor]

    def price_history(self, ticker: str) -> dict | None:
        return next((row["history"] for row in self._fetch("price_history", ticker, {})), None)

    def price(self, ticker: str) -> PriceQuote | None:
        return next((PriceQuote(row["as_of"], row["close"], row["source"])
                     for row in self._fetch("price", ticker, {})), None)

    def splits(self, ticker: str) -> list[Split]:
        return [Split(row["date"], row["ratio"]) for row in self._fetch("splits", ticker, {})]


class PostgresStore(PostgresReader):
    def _begin(self) -> None:
        pass

    def _replace(self, replaced: _ReplacedRows, columns: Sequence[str], rows: Iterable[tuple]) -> None:
        with self.transaction():
            if replaced.accession is None:
                self._connection.execute(f"DELETE FROM {replaced.table} WHERE ticker = %s", (replaced.ticker,))
            else:
                self._connection.execute(
                    f"DELETE FROM {replaced.table} WHERE ticker = %s AND accession = %s",
                    (replaced.ticker, replaced.accession))
            with self._connection.cursor() as cursor:
                cursor.executemany(_insert(replaced.table, ("ticker", *columns)), rows)

    def lock_company(self, ticker: str) -> None:
        if self._depth == 0:
            raise RuntimeError("lock_company needs an open transaction")
        lock_company(self._connection, ticker)

    def link_peer(self, ticker: str, peer: str) -> None:
        with self.transaction():
            self._connection.execute(
                "INSERT INTO peer_link (ticker, peer) VALUES (%s, %s) ON CONFLICT DO NOTHING", (ticker, peer))

    def unlink_peer(self, ticker: str, peer: str) -> None:
        with self.transaction():
            self._connection.execute("DELETE FROM peer_link WHERE ticker = %s AND peer = %s", (ticker, peer))

    def register_company(self, company: Company) -> None:
        with self.transaction():
            self._connection.execute(
                f"{_insert('company', ('ticker', 'cik', 'name', 'fiscal_year_end', 'sic'))} "
                "ON CONFLICT (ticker) DO NOTHING",
                (company.ticker, company.cik, company.name, company.fiscal_year_end, company.sic))

    def upsert_company(self, company: Company, collected_at: datetime) -> None:
        _moment(collected_at)
        with self.transaction():
            self._connection.execute(
                f"{_insert('company', ('ticker', 'cik', 'name', 'fiscal_year_end', 'sic', 'collected_at'))} "
                "ON CONFLICT (ticker) DO UPDATE SET cik = excluded.cik, name = excluded.name, "
                "fiscal_year_end = excluded.fiscal_year_end, sic = excluded.sic, "
                "collected_at = excluded.collected_at",
                (company.ticker, company.cik, company.name, company.fiscal_year_end, company.sic, collected_at))

    def mark_favourite(self, ticker: str) -> None:
        with self.transaction():
            self._connection.execute("UPDATE company SET favourite = TRUE WHERE ticker = %s", (ticker,))

    def unmark_favourite(self, ticker: str) -> None:
        with self.transaction():
            self._connection.execute("UPDATE company SET favourite = FALSE WHERE ticker = %s", (ticker,))

    def mark_loaded(self, ticker: str, at: datetime) -> None:
        _moment(at)
        with self.transaction():
            self._connection.execute(
                "UPDATE company SET refreshed_at = %s, loaded_at = COALESCE(loaded_at, %s) WHERE ticker = %s",
                (at, at, ticker))

    def replace_filings(self, ticker: str, filings: Sequence[Filing]) -> None:
        ordered = sorted(filings, key=lambda f: _order(f.filed, f.accession))
        self._replace(_ReplacedRows("filing", ticker), (
            "accession", "form", "filed", "period_end", "primary_document", "items"), [
            (ticker, f.accession, f.form, f.filed, f.period_end, f.primary_document, f.items) for f in ordered])

    def replace_facts(self, ticker: str, facts: Sequence[Fact]) -> None:
        ordered = sorted(facts, key=lambda f: _order(
            f.concept, f.period.end, f.period.start, f.unit, f.filed, f.accession, f.value))
        self._replace(_ReplacedRows("fact", ticker), (
            "concept", "unit", "period_start", "period_end", "value", "accession", "form", "filed"), [
            (ticker, f.concept, f.unit, f.period.start, f.period.end, f.value, f.accession, f.form, f.filed)
            for f in ordered])

    def replace_filed_rows(self, ticker: str, fiscal_year: int, accession: str,
                           rows: Sequence[FiledRow]) -> None:
        ordered = sorted(rows, key=lambda r: _order(r.statement, r.position, r.period.end, r.period.start))
        self._replace(_ReplacedRows("filed_row", ticker, accession), (
            "fiscal_year", "accession", "statement", "position", "depth", "concept", "label", "is_total",
            "period_start", "period_end", "value", "negated", "unit"), [
            (ticker, fiscal_year, accession, r.statement, r.position, r.depth, r.concept, r.label, r.is_total,
             r.period.start, r.period.end, r.value, r.negated, r.unit)
            for r in ordered])

    def replace_segments(self, ticker: str, accession: str, figures: Sequence[SegmentFigure]) -> None:
        ordered = sorted(figures, key=lambda f: _order(f.concept, f.dimensions, f.period.end, f.period.start))
        self._replace(_ReplacedRows("segment_figure", ticker, accession), (
            "accession", "concept", "concept_label", "dimensions", "member_labels", "period_start", "period_end",
            "value"), [
            (ticker, accession, f.concept, f.concept_label, Jsonb([list(d) for d in f.dimensions]),
             LABEL_SEPARATOR.join(f.member_labels), f.period.start, f.period.end, f.value)
            for f in ordered])

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None:
        ordered = sorted((statement, child, parent)
                         for statement, by_child in parents.items() for child, parent in by_child.items())
        self._replace(_ReplacedRows("calculation_parent", ticker, accession),
                      ("accession", "statement", "concept", "parent"), [
            (ticker, accession, statement, child, parent) for statement, child, parent in ordered])

    def prune_filed(self, ticker: str, keep_accessions: Collection[str]) -> None:
        keep = sorted(keep_accessions)
        with self.transaction():
            for table in ("filed_row", "segment_figure", "calculation_parent"):
                self._connection.execute(
                    f"DELETE FROM {table} WHERE ticker = %s AND NOT (accession = ANY(%s))", (ticker, keep))

    def replace_values(self, ticker: str, values: Sequence[LineItemValue]) -> None:
        ordered = sorted(values, key=lambda v: _order(v.period_type, v.fiscal_year, v.fiscal_quarter, v.line_item))
        self._replace(_ReplacedRows("line_item_value", ticker), (
            "line_item", "statement", "period_type", "fiscal_year", "fiscal_quarter", "period_end", "value", "status",
            "expression", "detail"), [
            (ticker, v.line_item, REGISTRY[v.line_item].statement, v.period_type, v.fiscal_year, v.fiscal_quarter,
             v.period_end, v.value, v.status, v.expression, v.detail)
            for v in ordered])

    def replace_metrics(self, ticker: str, metrics: Sequence[MetricValue]) -> None:
        ordered = sorted(metrics, key=lambda m: _order(m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter))
        self._replace(_ReplacedRows("metric_value", ticker), (
            "metric", "period_type", "fiscal_year", "fiscal_quarter", "value", "inputs", "inputs_not_reported"), [
            (ticker, m.metric, m.period_type, m.fiscal_year, m.fiscal_quarter, m.value, ",".join(m.inputs),
             ",".join(m.inputs_not_reported))
            for m in ordered])

    def replace_year_end_changes(self, ticker: str, changes: Sequence[YearEndChange]) -> None:
        self._replace(_ReplacedRows("year_end_change", ticker), (
            "year_before", "ended", "year_after", "started", "ended_after"), [
            (ticker, c.year_before, c.ended, c.year_after, c.started, c.ended_after) for c in changes])

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None:
        ordered = sorted(checks, key=lambda c: _order(c.name, c.fiscal_year, c.status, c.detail))
        self._replace(_ReplacedRows("check_result", ticker), ("name", "fiscal_year", "status", "detail"), [
            (ticker, c.name, c.fiscal_year, c.status, c.detail) for c in ordered])

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None:
        with self.transaction():
            cursor = self._connection.execute(
                "SELECT id, line_item, expression, fiscal_year_from, fiscal_year_to, origin, company_only "
                "FROM mapping WHERE ticker = %s AND line_item = %s ORDER BY id", (ticker, line_item))
            saved = [(row[0], LineItemMapping(*row[1:])) for row in cursor]
            stale_ids, to_insert = _rows_to_replace(saved, mappings)
            self._connection.execute("DELETE FROM mapping WHERE id = ANY(%s)", (stale_ids,))
            with self._connection.cursor() as inserting:
                inserting.executemany(
                    _insert("mapping", ("ticker", "line_item", "expression", "fiscal_year_from", "fiscal_year_to",
                                        "origin", "company_only")),
                    [(ticker, m.line_item, m.expression, m.fiscal_year_from, m.fiscal_year_to, m.origin, m.company_only)
                     for m in to_insert])

    def save_gap_evidence(self, ticker: str, evidence: GapEvidence) -> None:
        with self.transaction():
            self._connection.execute("""
                INSERT INTO gap_evidence (ticker, line_item, fiscal_year, evidence) VALUES (%s, %s, %s, %s)
                ON CONFLICT (ticker, line_item, fiscal_year) DO UPDATE SET evidence = EXCLUDED.evidence
                """, (ticker, evidence.line_item, evidence.fiscal_year, Jsonb(asdict(evidence))))

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None:
        with self.transaction():
            self._connection.execute(
                f"{_insert('not_reported_declaration', ('ticker', 'line_item', 'fiscal_year_from', 'fiscal_year_to'))}"
                " ON CONFLICT DO NOTHING",
                (ticker, declaration.line_item, declaration.fiscal_year_from, declaration.fiscal_year_to))

    def add_no_breakdown_declaration(self, ticker: str, name: str) -> None:
        with self.transaction():
            self._connection.execute(
                f"{_insert('no_breakdown_declaration', ('ticker', 'name'))} ON CONFLICT DO NOTHING", (ticker, name))

    def remove_no_breakdown_declaration(self, ticker: str, name: str) -> None:
        with self.transaction():
            self._connection.execute("DELETE FROM no_breakdown_declaration WHERE ticker = %s AND name = %s",
                                     (ticker, name))

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None:
        with self.transaction():
            with self._connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SELECT id, name, line_item, members, fiscal_year_from, fiscal_year_to, company_only "
                               "FROM breakdown WHERE ticker = %s AND name = %s ORDER BY id", (ticker, name))
                saved = [(row["id"], _breakdown(row)) for row in cursor]
            stale_ids, to_insert = _rows_to_replace(saved, breakdowns)
            self._connection.execute("DELETE FROM breakdown WHERE id = ANY(%s)", (stale_ids,))
            with self._connection.cursor() as inserting:
                inserting.executemany(
                    _insert("breakdown", ("ticker", "name", "line_item", "members", "fiscal_year_from",
                                          "fiscal_year_to", "company_only")),
                    [(ticker, b.name, b.line_item, _members_json(b.members), b.fiscal_year_from, b.fiscal_year_to,
                      b.company_only)
                     for b in to_insert])

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None:
        ordered = sorted(figures, key=lambda f: _order(f.breakdown, f.fiscal_year, f.position))
        self._replace(_ReplacedRows("breakdown_figure", ticker), (
            "breakdown", "member", "position", "fiscal_year", "period_end", "value", "share_pct", "growth_pct"), [
            (ticker, f.breakdown, f.member, f.position, f.fiscal_year, f.period_end, f.value, f.share_pct,
             f.growth_pct)
            for f in ordered])

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None:
        ordered = sorted(rows, key=lambda r: _order(r.date, r.insider, r.code, r.shares, r.price, r.accession))
        self._replace(_ReplacedRows("insider_transaction", ticker), (
            "accession", "form", "insider", "role", "date", "code", "direction", "shares", "price", "open_market"), [
            (ticker, r.accession, r.form, r.insider, r.role, r.date, r.code, r.direction, r.shares, r.price,
             r.open_market)
            for r in ordered])

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None:
        _moment(saved_at)
        with self.transaction():
            self._connection.execute("DELETE FROM document WHERE ticker = %s AND path = %s", (ticker, path))
            self._connection.execute(
                _insert("document", ("ticker", "kind", "accession", "period_end", "path", "url", "saved_at")),
                (ticker, kind, accession, period_end, path, url, saved_at))

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None:
        saved_at = _moment(None if figure.saved_at is None else datetime.fromisoformat(figure.saved_at))
        with self.transaction():
            self._connection.execute(
                "DELETE FROM text_figure WHERE ticker = %s AND name = %s AND period = %s",
                (ticker, figure.name, figure.period))
            self._connection.execute(
                _insert("text_figure", ("ticker", "name", "period", "value", "unit", "document", "passage",
                                        "passage_sha256", "source_url", "saved_at")),
                (ticker, figure.name, figure.period, figure.value, figure.unit, figure.document, figure.passage,
                 figure.passage_sha256, figure.source_url, saved_at))

    def set_price_history(self, ticker: str, source: str, history: dict) -> None:
        with self.transaction():
            self._connection.execute(
                "INSERT INTO price_history (ticker, source, history) VALUES (%s, %s, %s) "
                "ON CONFLICT (ticker) DO UPDATE SET source = excluded.source, history = excluded.history",
                (ticker, source, Jsonb(history)))

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None:
        with self.transaction():
            self._connection.execute(
                f"{_insert('price', ('ticker', 'as_of', 'close', 'source'))} ON CONFLICT (ticker) DO UPDATE SET "
                "as_of = excluded.as_of, close = excluded.close, source = excluded.source",
                (ticker, as_of, close, source))

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None:
        ordered = sorted(splits, key=lambda s: _order(s.date, s.ratio))
        self._replace(_ReplacedRows("split", ticker), ("date", "ratio"), [(ticker, s.date, s.ratio) for s in ordered])

class PostgresStorage:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    def open(self) -> PostgresStore:
        return PostgresStore(self._connections)

    def open_read_only(self) -> PostgresReader:
        return PostgresReader(self._connections)

    def check_table(self, table: str) -> None:
        readable_table(table)

    def rows(self, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]:
        with closing(self.open_read_only()) as reader, reader.transaction():
            return reader.rows(table, ticker, **filters)
