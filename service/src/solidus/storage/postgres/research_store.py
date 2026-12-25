from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime

from psycopg import Cursor
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from solidus.research_items.ports.facade import Finding, Judgment, JudgmentTarget, Section, Source, Stamp
from solidus.storage.postgres.company_lock import lock_company
from solidus.storage.postgres.connection import ConnectionSource

SHARED_COLUMNS = ("status", "findings", "period_end", "annual_fiscal_year", "run_id", "saved_at")
SECTION_COLUMNS = ("company", "key", "title", "body", "fields", *SHARED_COLUMNS)
JUDGMENT_COLUMNS = ("company", "target_kind", "target_name", "level", "text", "sources", *SHARED_COLUMNS,
                    "confirmed_at")


def _insert(table: str, columns: tuple[str, ...]) -> str:
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(f'%({name})s' for name in columns)})"


DELETE_SECTION = "DELETE FROM section WHERE company = %(company)s AND key = %(key)s"
DELETE_JUDGMENT = ("DELETE FROM judgment WHERE company = %(company)s AND target_kind = %(target_kind)s "
                   "AND target_name = %(target_name)s")
CONFIRM_JUDGMENT = ("UPDATE judgment SET period_end = %(period_end)s, annual_fiscal_year = %(annual_fiscal_year)s, "
                    "confirmed_at = %(confirmed_at)s WHERE company = %(company)s "
                    "AND target_kind = %(target_kind)s AND target_name = %(target_name)s RETURNING *")
INSERT_SECTION = _insert("section", SECTION_COLUMNS)
INSERT_JUDGMENT = _insert("judgment", JUDGMENT_COLUMNS)
SECTIONS_OF = "SELECT * FROM section WHERE company = %s ORDER BY key"
JUDGMENTS_OF = 'SELECT * FROM judgment WHERE company = %s ORDER BY target_kind COLLATE "C", target_name'


def _shared_values(item: Section | Judgment) -> dict:
    return {
        "company": item.company,
        "status": item.status,
        "findings": Jsonb([asdict(finding) for finding in item.findings]),
        "period_end": item.stamp.period_end,
        "annual_fiscal_year": item.stamp.annual_fiscal_year,
        "run_id": item.run_id,
        "saved_at": item.saved_at,
    }


def _shared_fields(row: dict) -> dict:
    return {
        "company": row["company"],
        "status": row["status"],
        "findings": tuple(Finding(**finding) for finding in row["findings"]),
        "stamp": Stamp(row["period_end"], row["annual_fiscal_year"]),
        "run_id": row["run_id"],
        "saved_at": row["saved_at"],
    }


def _section(row: dict) -> Section:
    return Section(**_shared_fields(row), key=row["key"], title=row["title"], body=row["body"], fields=row["fields"])


def _judgment(row: dict) -> Judgment:
    return Judgment(
        **_shared_fields(row), target=JudgmentTarget(row["target_kind"], row["target_name"]), level=row["level"],
        text=row["text"], sources=tuple(Source(**source) for source in row["sources"]),
        confirmed_at=row["confirmed_at"])


class PostgresResearchStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    @contextmanager
    def _cursor(self) -> Iterator[Cursor[dict]]:
        connection = self._connections.checkout()
        try:
            with connection.cursor(row_factory=dict_row) as cursor:
                yield cursor
        finally:
            self._connections.give_back(connection)

    def _replace(self, delete: str, insert: str, values: dict) -> None:
        with self._cursor() as cursor, cursor.connection.transaction():
            lock_company(cursor.connection, values["company"])
            cursor.execute(delete, values)
            cursor.execute(insert, values)

    def save_section(self, section: Section) -> None:
        self._replace(DELETE_SECTION, INSERT_SECTION, {
            **_shared_values(section), "key": section.key, "title": section.title, "body": section.body,
            "fields": Jsonb(dict(section.fields))})

    def save_judgment(self, judgment: Judgment) -> None:
        self._replace(DELETE_JUDGMENT, INSERT_JUDGMENT, {
            **_shared_values(judgment), "target_kind": judgment.target.kind, "target_name": judgment.target.name,
            "level": judgment.level, "text": judgment.text,
            "sources": Jsonb([asdict(source) for source in judgment.sources]),
            "confirmed_at": judgment.confirmed_at})

    def confirm_judgment(self, company: str, target: JudgmentTarget, stamp: Stamp,
                         confirmed_at: datetime) -> Judgment | None:
        with self._cursor() as cursor, cursor.connection.transaction():
            lock_company(cursor.connection, company)
            row = cursor.execute(CONFIRM_JUDGMENT, {
                "company": company, "target_kind": target.kind, "target_name": target.name,
                "period_end": stamp.period_end, "annual_fiscal_year": stamp.annual_fiscal_year,
                "confirmed_at": confirmed_at}).fetchone()
        return None if row is None else _judgment(row)

    def sections(self, company: str) -> list[Section]:
        with self._cursor() as cursor:
            return [_section(row) for row in cursor.execute(SECTIONS_OF, (company,)).fetchall()]

    def judgments(self, company: str) -> list[Judgment]:
        with self._cursor() as cursor:
            return [_judgment(row) for row in cursor.execute(JUDGMENTS_OF, (company,)).fetchall()]
