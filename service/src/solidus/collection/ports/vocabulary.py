from dataclasses import fields

from solidus.kernel.facade import PROJECTION_CASES, PROJECTION_STAGES, ProjectionAssumptions, REGISTRY, SCALES

COVER_STATEMENT = "cover"
DECLARABLE_STATEMENTS = ("income", "cash_flow")

ASSUMPTION_NAMES = tuple(field.name for field in fields(ProjectionAssumptions))
BREAKDOWN_NAMES = ("segments", "regions", "products", "channels")
DECLARABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement in DECLARABLE_STATEMENTS)
MAPPABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement != COVER_STATEMENT)
MAXIMUM_ROWS = 1000
PROJECTION_CASE_TABLE = "projection_case"
QUARTER_TABLE = "quarter_results"
STATEMENT_TABLES = {"income": "income_statement", "balance": "balance_sheet", "cash_flow": "cash_flow"}
TABLE_NAMES: tuple[str, ...] = (
    "income_statement", "balance_sheet", "cash_flow", "returns", "growth", "compound_growth",
    "income_statement_as_presented", "balance_sheet_as_presented", "cash_flow_as_presented",
    "unresolved_line_items", "revenue_by_segment", "revenue_by_region", "revenue_by_product",
    "revenue_by_channel", "cash_spent", "insider_transactions", "quarterly_results", QUARTER_TABLE,
    "peer_growth", "peer_margins", "peer_returns",
    "projection_assumptions", PROJECTION_CASE_TABLE, "projection_summary",
)
UNITS = ("USD", "USD per share", "percent", "count")

__all__ = [
    "ASSUMPTION_NAMES", "BREAKDOWN_NAMES", "DECLARABLE_LINE_ITEMS", "MAPPABLE_LINE_ITEMS", "MAXIMUM_ROWS",
    "PROJECTION_CASE_TABLE", "PROJECTION_CASES", "PROJECTION_STAGES", "QUARTER_TABLE", "SCALES",
    "STATEMENT_TABLES", "TABLE_NAMES", "UNITS",
]
