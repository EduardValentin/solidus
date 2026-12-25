from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict

from psycopg import Cursor
from psycopg.rows import dict_row

from solidus.kernel.facade import KpiDefinition, KpiValue
from solidus.storage.postgres.connection import ConnectionSource

DEFINITION_COLUMNS = "company, name, label, meaning, unit, period_type, where_reported"
DEFINITIONS = f"SELECT {DEFINITION_COLUMNS} FROM kpi WHERE company = %s ORDER BY name"
DEFINITION = f"SELECT {DEFINITION_COLUMNS} FROM kpi WHERE company = %s AND name = %s"
SAVE_DEFINITION = (
    f"INSERT INTO kpi ({DEFINITION_COLUMNS}) VALUES "
    "(%(company)s, %(name)s, %(label)s, %(meaning)s, %(unit)s, %(period_type)s, %(where_reported)s) "
    "ON CONFLICT (company, name) DO UPDATE SET label = EXCLUDED.label, meaning = EXCLUDED.meaning, "
    "unit = EXCLUDED.unit, period_type = EXCLUDED.period_type, where_reported = EXCLUDED.where_reported")

VALUE_COLUMNS = ("company, name, fiscal_year, fiscal_quarter, value, number_as_written, scale, document, passage, "
                 "passage_sha256, scale_passage, row_label, cell_position, origin")
VALUES_OF_COMPANY = (f"SELECT {VALUE_COLUMNS} FROM kpi_value WHERE company = %s "
                     "ORDER BY name, fiscal_year, fiscal_quarter NULLS FIRST")
VALUES_OF_KPI = (f"SELECT {VALUE_COLUMNS} FROM kpi_value WHERE company = %s AND name = %s "
                 "ORDER BY fiscal_year, fiscal_quarter NULLS FIRST")
REPLACED_COLUMNS = ("value, number_as_written, scale, document, passage, passage_sha256, scale_passage, row_label, "
                    "cell_position, origin")
SAVE_VALUE = (
    f"INSERT INTO kpi_value ({VALUE_COLUMNS}) VALUES "
    "(%(company)s, %(name)s, %(fiscal_year)s, %(fiscal_quarter)s, %(value)s, %(number_as_written)s, %(scale)s, "
    "%(document)s, %(passage)s, %(passage_sha256)s, %(scale_passage)s, %(row_label)s, %(cell_position)s, %(origin)s) "
    "ON CONFLICT (company, name, fiscal_year, fiscal_quarter) DO UPDATE SET "
    f"({REPLACED_COLUMNS}, recorded_at) = "
    f"({', '.join(f'EXCLUDED.{column}' for column in REPLACED_COLUMNS.split(', '))}, now()) "
    f"WHERE ({', '.join(f'kpi_value.{column}' for column in REPLACED_COLUMNS.split(', '))}) IS DISTINCT FROM "
    f"({', '.join(f'EXCLUDED.{column}' for column in REPLACED_COLUMNS.split(', '))})")


class PostgresKpiStore:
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

    def _all(self, query: str, parameters: tuple) -> list[dict]:
        with self._cursor() as cursor:
            return cursor.execute(query, parameters).fetchall()

    def definitions(self, company: str) -> list[KpiDefinition]:
        return [KpiDefinition(**row) for row in self._all(DEFINITIONS, (company,))]

    def definition(self, company: str, name: str) -> KpiDefinition | None:
        return next((KpiDefinition(**row) for row in self._all(DEFINITION, (company, name))), None)

    def save_definition(self, definition: KpiDefinition) -> None:
        with self._cursor() as cursor:
            cursor.execute(SAVE_DEFINITION, asdict(definition))

    def values(self, company: str, name: str | None = None) -> list[KpiValue]:
        query, parameters = (VALUES_OF_COMPANY, (company,)) if name is None else (VALUES_OF_KPI, (company, name))
        return [KpiValue(**row) for row in self._all(query, parameters)]

    def save_value(self, value: KpiValue) -> None:
        with self._cursor() as cursor:
            cursor.execute(SAVE_VALUE, asdict(value))
