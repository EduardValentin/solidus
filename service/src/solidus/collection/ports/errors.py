class UnknownTable(ValueError):
    pass


class UnknownColumn(ValueError):
    pass


class CompanyDocumentRefused(ValueError):
    pass


class DatabaseBusy(Exception):
    def __init__(self) -> None:
        super().__init__("another operation is writing to this database; try again shortly")
