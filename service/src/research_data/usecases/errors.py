class UnknownTable(ValueError):
    pass


class SchemaMismatch(Exception):
    pass


class NotAResearchDatabase(SchemaMismatch):
    def __init__(self, path: str) -> None:
        super().__init__(f"this file is not a readable research database: {path}")


class UnknownColumn(ValueError):
    pass


class DatabaseBusy(Exception):
    def __init__(self) -> None:
        super().__init__("another operation is writing to this database; try again shortly")
