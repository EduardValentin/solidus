import psycopg
from psycopg import errors, sql

from solidus.collection.ports.facade import DatabaseBusy

COMPANY_LOCK_TIMEOUT_SECONDS = 30.0


def lock_company(connection: psycopg.Connection, ticker: str) -> None:
    timeout = f"{round(COMPANY_LOCK_TIMEOUT_SECONDS * 1000)}ms"
    try:
        connection.execute(sql.SQL("SET LOCAL lock_timeout = {}").format(sql.Literal(timeout)))
        connection.execute("SELECT pg_advisory_xact_lock(1, hashtext(%s))", (ticker,))
    except errors.LockNotAvailable as error:
        raise DatabaseBusy() from error
