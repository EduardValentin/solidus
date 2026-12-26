from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime

from psycopg import Connection, Cursor
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row

from solidus.kernel.facade import (
    CASE_FIGURES,
    CaseValues,
    FigureAddress,
    PROJECTED_YEARS,
    ProjectedYear,
    ProjectionNode,
    ProjectionTree,
    StoredProjection,
    TreeProjection,
)
from solidus.storage.postgres.company_lock import lock_company
from solidus.storage.postgres.connection import ConnectionSource

READ_ONLY_SNAPSHOT = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
ONE_OR_EVERY = "WHERE %(company)s::text IS NULL OR company = %(company)s"
SELECT_TREES = f"SELECT * FROM projection_tree {ONE_OR_EVERY} ORDER BY company"
SELECT_NODES = f"SELECT * FROM projection_node {ONE_OR_EVERY} ORDER BY company, position"
SELECT_VALUES = f"SELECT * FROM projection_value {ONE_OR_EVERY} ORDER BY company, scenario, node, year_offset"
SELECT_YEARS = f"SELECT * FROM projected_year {ONE_OR_EVERY} ORDER BY company, scenario, year_offset"
DELETE_TREE = "DELETE FROM projection_tree WHERE company = %s"
INSERT_TREE = ("INSERT INTO projection_tree (company, base_fiscal_year, price, price_as_of, changed_at, settled_at, "
               "lens, rationale) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)")
INSERT_NODE = ("INSERT INTO projection_node (company, position, name, label, unit, formula, better, base_value, "
               "reported_source, reported_name, reported_period_type, basis) "
               "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)")
INSERT_VALUE = "INSERT INTO projection_value (company, scenario, node, year_offset, value) VALUES (%s, %s, %s, %s, %s)"
INSERT_YEAR = ("INSERT INTO projected_year (company, scenario, year_offset, fiscal_year, figure, value) "
               "VALUES (%s, %s, %s, %s, %s, %s)")
MARK_SETTLED = "UPDATE projection_tree SET settled_at = %s WHERE company = %s"


def _rows(cursor: Cursor[dict], query: str, company: str | None) -> list[dict]:
    return cursor.execute(query, {"company": company}).fetchall()


def _by_company(rows: list[dict]) -> Mapping[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["company"], []).append(row)
    return grouped


def _read(cursor: Cursor[dict], company: str | None) -> list[StoredProjection]:
    trees = _rows(cursor, SELECT_TREES, company)
    nodes, values, years = (
        _by_company(_rows(cursor, query, company)) for query in (SELECT_NODES, SELECT_VALUES, SELECT_YEARS)
    )
    return [
        _projection(tree, nodes.get(tree["company"], []), values.get(tree["company"], []),
                    years.get(tree["company"], []))
        for tree in trees
    ]


def _node(row: dict) -> ProjectionNode:
    reported = None
    if row["reported_source"] is not None:
        reported = FigureAddress(
            row["company"], row["reported_source"], row["reported_name"], row["reported_period_type"])
    return ProjectionNode(row["name"], row["label"], row["unit"], row["formula"], reported, row["better"],
                          row["base_value"])


def _case_values(scenario: str, rows: list[dict]) -> CaseValues:
    values: dict[str, list[float]] = {}
    for row in rows:
        if row["scenario"] == scenario:
            values.setdefault(row["node"], []).append(row["value"])
    return CaseValues(scenario, {node: tuple(years) for node, years in values.items()})


def _result(scenario: str, rows: list[dict]) -> TreeProjection:
    by_offset: dict[int, tuple[int, dict[str, float | None]]] = {}
    for row in rows:
        if row["scenario"] == scenario and row["year_offset"] > 0:
            _, figures = by_offset.setdefault(row["year_offset"], (row["fiscal_year"], {}))
            figures[row["figure"]] = row["value"]
    share_price, yearly_return_pct = (by_offset[PROJECTED_YEARS][1].pop(name) for name in CASE_FIGURES)
    years = tuple(ProjectedYear(*by_offset[offset]) for offset in sorted(by_offset))
    dividends = sum(year.figures.get("dividend_per_share") or 0.0 for year in years)
    return TreeProjection(scenario, years, dividends, share_price, yearly_return_pct)


def _projection(tree: dict, nodes: list[dict], values: list[dict], years: list[dict]) -> StoredProjection:
    scenarios = dict.fromkeys(row["scenario"] for row in years)
    return StoredProjection(
        tree=ProjectionTree(tree["company"], tree["base_fiscal_year"], tuple(_node(row) for row in nodes)),
        values={scenario: _case_values(scenario, values) for scenario in scenarios},
        base_year={row["figure"]: row["value"] for row in years if row["year_offset"] == 0},
        results={scenario: _result(scenario, years) for scenario in scenarios},
        price=tree["price"],
        price_as_of=tree["price_as_of"],
        changed_at=tree["changed_at"],
        settled_at=tree["settled_at"],
        lens=tree["lens"],
        rationale=tree["rationale"],
        basis={row["name"]: row["basis"] for row in nodes if row["basis"] is not None},
    )


def _node_rows(tree: ProjectionTree, basis: Mapping[str, str]) -> list[tuple]:
    return [
        (tree.company, position, node.name, node.label, node.unit, node.formula, node.better, node.base_value,
         *((None, None, None) if node.reported is None
           else (node.reported.source, node.reported.name, node.reported.period_type)),
         basis.get(node.name))
        for position, node in enumerate(tree.nodes)
    ]


def _value_rows(projection: StoredProjection) -> list[tuple]:
    return [
        (projection.tree.company, scenario, node, offset, value)
        for scenario, case in projection.values.items()
        for node, years in case.values.items()
        for offset, value in enumerate(years, start=1)
    ]


def _year_rows(projection: StoredProjection) -> list[tuple]:
    company, base_fiscal_year = projection.tree.company, projection.tree.base_fiscal_year
    rows = []
    for scenario, result in projection.results.items():
        rows += [(company, scenario, 0, base_fiscal_year, figure, value)
                 for figure, value in projection.base_year.items()]
        rows += [(company, scenario, offset, year.fiscal_year, figure, value)
                 for offset, year in enumerate(result.years, start=1)
                 for figure, value in year.figures.items()]
        last_year = result.years[-1].fiscal_year
        rows += [(company, scenario, PROJECTED_YEARS, last_year, figure, getattr(result, figure))
                 for figure in CASE_FIGURES]
    return rows


class _PostgresProjectionWriter:
    def __init__(self, cursor: Cursor[dict], company: str) -> None:
        self._cursor = cursor
        self._company = company

    def stored(self) -> StoredProjection | None:
        return next(iter(_read(self._cursor, self._company)), None)

    def replace(self, projection: StoredProjection) -> None:
        tree = projection.tree
        self._cursor.execute(DELETE_TREE, (self._company,))
        self._cursor.execute(INSERT_TREE, (tree.company, tree.base_fiscal_year, projection.price,
                                           projection.price_as_of, projection.changed_at, projection.settled_at,
                                           projection.lens, projection.rationale))
        self._cursor.executemany(INSERT_NODE, _node_rows(tree, projection.basis))
        self._cursor.executemany(INSERT_VALUE, _value_rows(projection))
        self._cursor.executemany(INSERT_YEAR, _year_rows(projection))

    def mark_settled(self, at: datetime) -> None:
        self._cursor.execute(MARK_SETTLED, (at, self._company))


class PostgresProjectionStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self._connections = connections

    @contextmanager
    def _connection(self) -> Iterator[Connection]:
        connection = self._connections.checkout()
        try:
            yield connection
        finally:
            self._connections.give_back(connection)

    @contextmanager
    def _snapshot(self) -> Iterator[Cursor[dict]]:
        with self._connection() as connection:
            was_idle = connection.info.transaction_status == TransactionStatus.IDLE
            with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
                if was_idle:
                    cursor.execute(READ_ONLY_SNAPSHOT)
                yield cursor

    def stored(self, company: str) -> StoredProjection | None:
        with self._snapshot() as cursor:
            return next(iter(_read(cursor, company)), None)

    def every_stored(self) -> list[StoredProjection]:
        with self._snapshot() as cursor:
            return _read(cursor, None)

    @contextmanager
    def writing(self, company: str) -> Iterator[_PostgresProjectionWriter]:
        with self._connection() as connection, connection.transaction():
            lock_company(connection, company)
            with connection.cursor(row_factory=dict_row) as cursor:
                yield _PostgresProjectionWriter(cursor, company)
