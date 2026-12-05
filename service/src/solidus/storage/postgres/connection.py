from typing import Protocol

import psycopg
from psycopg_pool import ConnectionPool

SESSION_SETTINGS = {"autocommit": True, "options": "-c timezone=UTC"}


def connect(database_url: str) -> psycopg.Connection:
    return psycopg.connect(database_url, **SESSION_SETTINGS)


class ConnectionSource(Protocol):
    def checkout(self) -> psycopg.Connection: ...

    def give_back(self, connection: psycopg.Connection) -> None: ...


class PooledConnections:
    def __init__(self, database_url: str, max_size: int = 4) -> None:
        self._pool = ConnectionPool(database_url, min_size=1, max_size=max_size, kwargs=SESSION_SETTINGS, open=False)

    def checkout(self) -> psycopg.Connection:
        self._pool.open()
        return self._pool.getconn()

    def give_back(self, connection: psycopg.Connection) -> None:
        self._pool.putconn(connection)

    def close(self) -> None:
        self._pool.close()
