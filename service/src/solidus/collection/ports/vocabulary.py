from solidus.kernel.facade import (
    COVER_STATEMENT,
    DECLARABLE_STATEMENTS,
    REGISTRY,
    SCALES,
)

DECLARABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement in DECLARABLE_STATEMENTS)
MAPPABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement != COVER_STATEMENT)
MAXIMUM_ROWS = 1000
STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
UNITS = ("USD", "USD per share", "percent", "count")

__all__ = [
    "DECLARABLE_LINE_ITEMS", "MAPPABLE_LINE_ITEMS", "MAXIMUM_ROWS", "SCALES", "STATEMENT_TABLES", "UNITS",
]
