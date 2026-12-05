QUARTER_TABLE = "quarter_results"
PROJECTION_CASE_TABLE = "projection_case"
TABLE_NAMES: tuple[str, ...] = (
    "income_statement", "balance_sheet", "cash_flow", "returns", "growth", "compound_growth",
    "income_statement_as_presented", "balance_sheet_as_presented", "cash_flow_as_presented",
    "unresolved_line_items", "revenue_by_segment", "revenue_by_region", "revenue_by_product",
    "revenue_by_channel", "cash_spent", "insider_transactions", "quarterly_results", QUARTER_TABLE,
    "peer_growth", "peer_margins", "peer_returns",
    "projection_assumptions", PROJECTION_CASE_TABLE, "projection_summary",
)
