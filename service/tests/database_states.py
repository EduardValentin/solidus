import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

FILLER_ROWS = """
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < {rows})
INSERT INTO filler SELECT randomblob(1000) FROM n
"""

WRITER_KILLED_MID_WRITE = f"""
import os, sqlite3, sys
connection = sqlite3.connect(sys.argv[1], isolation_level=None)
connection.execute("PRAGMA cache_size=10")
connection.execute("BEGIN")
connection.execute("CREATE TABLE filler (x)")
connection.execute('''{FILLER_ROWS.format(rows=5000)}''')
os._exit(0)
"""


def kill_a_writer_mid_write(path: Path) -> Path:
    subprocess.run([sys.executable, "-c", WRITER_KILLED_MID_WRITE, str(path)], check=True)
    return path.with_name(f"{path.name}-journal")


@contextmanager
def a_writer_holding_the_lock(path: Path) -> Iterator[None]:
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        yield
        writer.execute("ROLLBACK")


def free_pages(path: Path) -> int:
    with closing(sqlite3.connect(path)) as connection:
        [(count,)] = connection.execute("PRAGMA freelist_count").fetchall()
    return count


def leave_free_pages(path: Path) -> None:
    with closing(sqlite3.connect(path, isolation_level=None)) as connection:
        connection.execute("CREATE TABLE filler (x)")
        connection.execute(FILLER_ROWS.format(rows=200))
        connection.execute("DROP TABLE filler")
    assert free_pages(path) > 0
