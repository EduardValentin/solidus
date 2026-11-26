from pathlib import PurePath
from typing import Protocol


class WorkspaceFiles(Protocol):
    def save(self, path: str, text: str) -> None: ...

    def read(self, path: str) -> bytes: ...

    def size(self, path: str) -> int | None: ...

    def resolved(self, path: str) -> str | None: ...

    def files_under(self, folder: str, suffix: str) -> list[str]: ...


class UnknownTable(ValueError):
    pass


class SchemaMismatch(Exception):
    pass


class NotAResearchDatabase(SchemaMismatch):
    def __init__(self, path: PurePath) -> None:
        super().__init__(f"this file is not a readable research database: {path.as_posix()}")


class UnknownColumn(ValueError):
    pass


class DatabaseBusy(Exception):
    def __init__(self) -> None:
        super().__init__("another operation is writing to this database; try again shortly")
