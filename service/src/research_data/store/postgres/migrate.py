from importlib.resources import files

import psycopg

MIGRATIONS = files("research_data.store.postgres").joinpath("migrations")
MIGRATION_LOCK = "SELECT pg_advisory_lock(2, 0)"
MIGRATION_UNLOCK = "SELECT pg_advisory_unlock(2, 0)"


def migration_names() -> list[str]:
    return sorted(each.name for each in MIGRATIONS.iterdir() if each.name.endswith(".sql"))


def applied(connection: psycopg.Connection) -> list[str]:
    found = connection.execute("SELECT name FROM schema_migrations ORDER BY name")
    return [name for (name,) in found]


def pending(connection: psycopg.Connection) -> list[str]:
    done = set(applied(connection))
    return [name for name in migration_names() if name not in done]


def migrate(connection: psycopg.Connection) -> list[str]:
    connection.execute(MIGRATION_LOCK)
    try:
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations "
                           "(name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        names = pending(connection)
        for name in names:
            with connection.transaction():
                connection.execute(MIGRATIONS.joinpath(name).read_text())
                connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (name,))
        return names
    finally:
        connection.execute(MIGRATION_UNLOCK)
