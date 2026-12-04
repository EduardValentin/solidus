import os
from urllib.parse import unquote, urlsplit, urlunsplit

from psycopg import sql

from research_data.store.postgres.connection import connect
from research_data.store.postgres.migrate import migrate

DEFAULT_URL = "postgresql://research:research@localhost:5432/research_test"


def database_url_for_tests() -> str:
    return os.environ.get("RESEARCH_TEST_DATABASE_URL") or DEFAULT_URL


def fresh_database(suffix: str = "") -> str:
    address = urlsplit(database_url_for_tests())
    url = urlunsplit(address._replace(path=address.path + suffix))
    name = unquote(urlsplit(url).path.removeprefix("/"))
    if "test" not in name:
        raise RuntimeError(f"refusing to empty the database {name!r}: a test database's name contains 'test'")
    _create_when_missing(urlunsplit(address._replace(path="/postgres")), name)
    with connect(url) as connection:
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")
        migrate(connection)
    return url


def _create_when_missing(server_url: str, name: str) -> None:
    with connect(server_url) as server:
        listed = server.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if listed is None:
            server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
