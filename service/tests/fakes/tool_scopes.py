"""What each tool does to the data, as the tests expect it to be registered."""

WRITES = {
    **dict.fromkeys((
        "collect_company", "collect_documents", "collect_price", "propose_mapping", "resolve_gap", "declare_not_reported",
        "declare_no_breakdown", "record_text_figure", "propose_breakdown", "save_web_document", "request_load",
        "request_refresh", "set_favourite", "add_peer", "remove_peer", "save_panel", "replace_panel", "remove_panel",
    ), "ticker"),
    **dict.fromkeys((
        "save_section", "save_judgment", "confirm_judgment", "save_verdict", "save_projection_tree",
        "set_projection_values", "set_projection_reasoning", "settle_projection", "start_run", "define_kpi", "record_kpi_value",
        "read_kpis_by_rule",
    ), "company"),
}
READ_ONLY = {
    "read_statement_as_filed", "read_gap_sources", "read_data", "read_table", "list_companies", "search_companies", "open_company", "job",
    "list_figures", "resolve_figure", "explain_figure", "list_explanations", "company_layout", "panel_data",
    "read_research", "read_research_item", "read_verdict", "list_documents", "search_documents", "read_document", "read_projection",
    "read_projection_tracking", "list_projections", "run", "list_runs", "list_run_kinds", "run_events", "list_kpis",
    "thread", "read_usage", "list_layout_templates", "layout_template",
    "list_panel_lines", "preview_quarter_update",
}
OWNERS_OWN = {
    "arrange_layout", "cancel_run", "continue_run", "send_message", "retry_message", "create_layout_template",
    "update_layout_template", "delete_layout_template", "choose_layout_template", "save_layout_as_template",
}
AN_AGENTS_OWN = {"report_findings"}
