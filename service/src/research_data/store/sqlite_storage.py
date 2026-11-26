from collections.abc import Callable, Mapping
from contextlib import closing
from pathlib import Path

from research_data.domain.tickers import ticker_symbol
from research_data.store.sqlite_store import SqliteStore, check_table, holds_a_database
from research_data.usecases.errors import NotAResearchDatabase

TICKERS = "tickers"
DATABASE_SUFFIX = ".sqlite"


def _is_ticker(name: str) -> bool:
    try:
        return ticker_symbol(name) == name
    except ValueError:
        return False


class SqliteStorage:
    def __init__(self, root: Path) -> None:
        self._root = root

    def open(self, subject: str) -> SqliteStore:
        return self._at_database_of(subject, SqliteStore)

    def open_read_only(self, subject: str) -> SqliteStore:
        return self._at_database_of(subject, SqliteStore.read_only)

    def holds(self, subject: str) -> bool:
        return self._at_database_of(subject, holds_a_database)

    def subjects(self) -> list[str]:
        tickers = self._root / TICKERS
        folders = tickers.iterdir() if tickers.is_dir() else ()
        return sorted(
            folder.name for folder in folders
            if _is_ticker(folder.name) and (folder / f"{folder.name}{DATABASE_SUFFIX}").is_file())

    def check_table(self, table: str) -> None:
        check_table(table)

    def rows(self, subject: str, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]:
        with closing(self.open_read_only(subject)) as store, store.transaction():
            return store.rows(table, ticker, **filters)

    def _path(self, subject: str) -> Path:
        symbol = ticker_symbol(subject)
        return self._root / TICKERS / symbol / f"{symbol}{DATABASE_SUFFIX}"

    def _at_database_of[Opened](self, subject: str, open_at: Callable[[Path], Opened]) -> Opened:
        path = self._path(subject)
        try:
            return open_at(path)
        except NotAResearchDatabase as refusal:
            raise NotAResearchDatabase(path.relative_to(self._root).as_posix()) from refusal
