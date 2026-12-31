from collections.abc import Callable
from dataclasses import dataclass

from fakes.explanation_service import explained_figure, explanation_list

LISTS = {"read_statement_as_filed", "list_figures"}
PROJECTIONS = {
    "save_projection_tree", "set_projection_values", "set_projection_reasoning", "settle_projection",
    "read_projection"}
TRACKING_ANSWERS = {
    "read_projection_tracking": {
        "company": "MINI", "base_fiscal_year": 2026, "rule": "rule",
        "tolerance": {"relative_pct": 5.0, "points_for_percent": 1.0}, "cases": []},
    "list_projections": {"rule": "rule", "projections": [], "total": 0, "more": 0},
}
PROJECTION_ANSWER = {
    "company": "MINI", "base_fiscal_year": 2026, "fiscal_years": [2027, 2028, 2029, 2030, 2031], "state": "proposed",
    "settled_at": None, "changed_at": "2026-12-21T08:00:00+00:00", "price": None, "price_as_of": None, "nodes": [],
    "derived": [], "base_year": {}, "cases": [], "warnings": [], "lens": None, "rationale": None,
}

SAVED_ITEM = {"item": "section:business", "title": "Business", "status": "passed", "findings": [], "words": 1,
              "word_limit": 300, "period_end": "2025-12-28", "annual_fiscal_year": 2025}
LISTED_ITEM = {"item": "section:business", "kind": "section", "title": "Business", "state": "missing", "level": None,
               "shown_with": None, "renewed_by": "annual_report", "needs_renewal": False, "rests_on": None,
               "findings_count": 0, "words": None, "saved_at": None, "run_id": None}
RESEARCH_ANSWERS = {
    "save_section": SAVED_ITEM,
    "save_judgment": {**SAVED_ITEM, "level": "watch"},
    "confirm_judgment": {**SAVED_ITEM, "level": "watch", "confirmed_at": "2026-12-06T12:00:00+00:00"},
    "read_research": {"latest": None, "items": [], "more": 0},
    "read_research_item": LISTED_ITEM,
    "save_verdict": {**SAVED_ITEM, "item": "section:verdict", "title": "Verdict", "word_limit": 900,
                     "business_fundamentals": "passes", "management": "fails", "conclusion": "uninvestable"},
    "read_verdict": {
        "company": "MINI", "state": "missing", "conclusion": None, "business_fundamentals": None,
        "management": None, "lens": None, "body": None, "findings": [], "needs_renewal": False, "rests_on": None,
        "returns": {"bull": None, "base": None, "bear": None}, "returns_note": "note",
        "projection_changed_since": False},
}

RUN_ANSWER = {
    "id": 1, "kind": "single_agent", "company": "MINI", "request": {}, "status": "queued", "status_label": "waiting",
    "error": None, "result": None, "conversation": None, "budget_usd": 2.0, "estimated_usd": 0.0,
    "estimate_note": "note", "usage": [], "steps": [], "cancel_requested": False, "created_at": "2026-12-25T08:00:00+00:00",
    "started_at": None, "finished_at": None, "last_event": 0,
}
RUN_ANSWERS = {
    "start_run": RUN_ANSWER,
    "run": RUN_ANSWER,
    "cancel_run": RUN_ANSWER,
    "continue_run": RUN_ANSWER,
    "list_runs": {"runs": [], "more": 0},
    "list_run_kinds": {"kinds": [], "budget_limit_usd": 50.0},
    "run_events": {"events": [], "more": 0},
    "read_usage": {"company": None, "runs": [], "more": False, "estimate_note": "note",
                   "totals": {"all": {"runs": 0, "usage": [], "estimated_usd": 0.0}, "by_company": [],
                              "by_kind": []}},
}

DOCUMENT_ANSWERS = {
    "view_document": {"html": None, "url": None, "fiscal_year": None},
    "list_documents": {"documents": [], "more": 0},
    "search_documents": {"passages": [], "more": "at least 1000"},
    "read_document": {"path": "MINI/a.md", "from_line": 1, "to_line": 1, "total_lines": 1,
                      "lines": [{"line": 1, "text": "Debt.", "cut": False}], "left_out": 0},
}

KPI_DEFINITION = {"company": "MINI", "name": "stores", "label": "Stores", "meaning": "Counts stores.",
                  "unit": "count", "period_type": "Q", "where_reported": "press_release"}
KPI_ANSWERS = {
    "define_kpi": KPI_DEFINITION,
    "record_kpi_value": {"stored": True, "period": "FY2026 Q4", "value": 12.0, "origin": "agent"},
    "list_kpis": {"kpis": [], "more": 0},
    "read_kpis_by_rule": {
        "company": "MINI",
        "read": [{"name": "stores", "period": "FY2026 Q4", "value": 12.0, "document": "MINI/a.md"}],
        "not_read": [{"name": "members", "period": "FY2026 Q4", "reason": "web documents are not tied to a period"}],
    },
}


REPLY_ANSWER = {"run_id": 1, "state": "waiting", "text": None, "error": None, "started_runs": []}
SENT_ANSWER = {"message": {"id": 1, "text": "Why?", "sent_at": "2026-12-25T08:00:00+00:00", "reply": REPLY_ANSWER},
               "question_id": 1, "run_id": 1}
THREAD_ANSWERS = {
    "send_message": SENT_ANSWER,
    "retry_message": SENT_ANSWER,
    "thread": {"company": "MINI", "working": None, "groups": [], "more": 0},
}

JOB_ANSWER = {
    "id": 1, "kind": "load_company", "company": "MINI", "status": "queued", "progress": None, "error": None,
    "created_at": "2026-12-25T08:00:00+00:00", "started_at": None, "finished_at": None,
}
COMPANY_ENTRY = {
    "ticker": "MINI", "name": "Mini Corp", "favourite": False, "depth": None, "loaded_at": None, "refreshed_at": None,
    "warning": None, "jobs": [], "attention": [], "revenue": None,
}
PEER_ANSWER = {"ticker": "MINI", "peer": "PEER", "linked": True, "job": None}
COMPANY_ANSWERS = {
    "list_companies": [COMPANY_ENTRY],
    "search_companies": [{"ticker": "MINI", "name": "Mini Corp", "loaded": False}],
    "request_load": JOB_ANSWER,
    "request_refresh": JOB_ANSWER,
    "open_company": {**COMPANY_ENTRY, "gaps": None, "waiting": [], "year_end_changes": [], "proposal_refusal": None},
    "set_favourite": {"ticker": "MINI", "favourite": True},
    "add_peer": PEER_ANSWER,
    "remove_peer": {"ticker": "MINI", "peer": "PEER", "linked": False},
    "job": JOB_ANSWER,
}

QUARTER_UPDATE_PREVIEW = {
    "company": "MINI", "offered": True, "reason": None, "quarter": "FY2026Q1", "period_end": "2025-08-31",
    "sections": [{"key": "calls/FY2026Q1", "title": "Earnings call FY2026Q1", "why": "new", "rests_on": None,
                  "selected": True}],
    "judgments": [{"target": "statement:insider_transactions", "title": "Insider transactions",
                   "rests_on": "2025-05-31", "selected": True}],
    "kpis_waiting": [{"name": "stores", "label": "Stores"}], "annual_report_items": 1,
    "annual_report_note": "1 items wait for a research run, because they are renewed by the annual report",
    "budget_usd": 5.0,
}


class RecordingOperations:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.failure: Exception | None = None
        self.while_running: Callable[[str], None] = lambda operation: None

    def _call(self, operation: str, **arguments):
        self.calls.append((operation, arguments))
        self.while_running(operation)
        if self.failure is not None:
            raise self.failure
        if operation in COMPANY_ANSWERS:
            return COMPANY_ANSWERS[operation]
        if operation in RESEARCH_ANSWERS:
            return RESEARCH_ANSWERS[operation]
        if operation in TRACKING_ANSWERS:
            return TRACKING_ANSWERS[operation]
        if operation in RUN_ANSWERS:
            return RUN_ANSWERS[operation]
        if operation in THREAD_ANSWERS:
            return THREAD_ANSWERS[operation]
        if operation in KPI_ANSWERS:
            return KPI_ANSWERS[operation]
        if operation == "preview_quarter_update":
            return QUARTER_UPDATE_PREVIEW
        if operation in DOCUMENT_ANSWERS:
            return DOCUMENT_ANSWERS[operation]
        if operation in PROJECTIONS:
            return PROJECTION_ANSWER
        return [{"row": operation}] if operation in LISTS else {"operation": operation}

    def collect_company(self, *, ticker):
        return self._call("collect_company", ticker=ticker)

    def collect_documents(self, *, ticker):
        return self._call("collect_documents", ticker=ticker)

    def collect_price(self, *, ticker):
        return self._call("collect_price", ticker=ticker)

    def read_statement_as_filed(self, *, ticker, statement, fiscal_year):
        return self._call("read_statement_as_filed", ticker=ticker, statement=statement,
                          fiscal_year=fiscal_year)

    def read_gap_sources(self, *, ticker, group, offset):
        return self._call("read_gap_sources", ticker=ticker, group=group, offset=offset)

    def propose_mapping(self, *, ticker, line_item, expression, fiscal_year_from, fiscal_year_to, company_only):
        return self._call("propose_mapping", ticker=ticker, line_item=line_item,
                          expression=expression, fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only)

    def resolve_gap(self, **kwargs):
        return self._call("resolve_gap", **kwargs)

    def declare_not_reported(self, *, ticker, line_item, fiscal_year_from, fiscal_year_to):
        return self._call("declare_not_reported", ticker=ticker, line_item=line_item,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def declare_no_breakdown(self, *, ticker, name):
        return self._call("declare_no_breakdown", ticker=ticker, name=name)

    def record_text_figure(self, *, ticker, name, period, number_as_written, scale, unit, document,
                           passage, scale_passage):
        return self._call("record_text_figure", ticker=ticker, name=name, period=period,
                          number_as_written=number_as_written, scale=scale, unit=unit, document=document,
                          passage=passage, scale_passage=scale_passage)

    def read_data(self, *, table, ticker, filters, limit, offset):
        return self._call("read_data", table=table, ticker=ticker, filters=filters,
                          limit=limit, offset=offset)

    def propose_breakdown(self, *, ticker, name, members, fiscal_year_from, fiscal_year_to, company_only):
        return self._call("propose_breakdown", ticker=ticker, name=name, members=members,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to, company_only=company_only)

    def read_table(self, *, company, table):
        return self._call("read_table", company=company, table=table)

    def save_web_document(self, *, ticker, url, name):
        return self._call("save_web_document", ticker=ticker, url=url, name=name)

    def list_companies(self):
        return self._call("list_companies")

    def search_companies(self, *, query):
        return self._call("search_companies", query=query)

    def request_load(self, *, ticker):
        return self._call("request_load", ticker=ticker)

    def request_refresh(self, *, ticker):
        return self._call("request_refresh", ticker=ticker)

    def open_company(self, *, ticker):
        return self._call("open_company", ticker=ticker)

    def set_favourite(self, *, ticker, favourite):
        return self._call("set_favourite", ticker=ticker, favourite=favourite)

    def add_peer(self, *, ticker, peer):
        return self._call("add_peer", ticker=ticker, peer=peer)

    def remove_peer(self, *, ticker, peer):
        return self._call("remove_peer", ticker=ticker, peer=peer)

    def job(self, *, job_id):
        return self._call("job", job_id=job_id)

    def list_figures(self, *, ticker):
        return self._call("list_figures", ticker=ticker)

    def resolve_figure(self, *, company, source, name, period_type):
        return self._call("resolve_figure", company=company, source=source, name=name, period_type=period_type)

    def explain_figure(self, *, ticker, source, name, period_type):
        self._call("explain_figure", ticker=ticker, source=source, name=name, period_type=period_type)
        return explained_figure(ticker, source, name, period_type)

    def list_explanations(self, *, kind, limit, offset):
        self._call("list_explanations", kind=kind, limit=limit, offset=offset)
        return explanation_list(kind)

    def company_layout(self, *, ticker, limit, offset):
        return self._call("company_layout", ticker=ticker, limit=limit, offset=offset)

    def list_panel_lines(self, *, ticker, limit):
        return self._call("list_panel_lines", ticker=ticker, limit=limit)

    def panel_data(self, *, ticker, panel_id, period_type, limit):
        return self._call("panel_data", ticker=ticker, panel_id=panel_id, period_type=period_type, limit=limit)

    def save_panel(self, *, ticker, panel):
        return self._call("save_panel", ticker=ticker, panel=panel)

    def replace_panel(self, *, ticker, panel_id, panel):
        return self._call("replace_panel", ticker=ticker, panel_id=panel_id, panel=panel)

    def remove_panel(self, *, ticker, panel_id):
        return self._call("remove_panel", ticker=ticker, panel_id=panel_id)

    def arrange_layout(self, *, ticker, order=None, panels=None, reset=False):
        return self._call("arrange_layout", ticker=ticker, order=order, panels=panels, reset=reset)

    def list_layout_templates(self, *, limit, offset):
        return self._call("list_layout_templates", limit=limit, offset=offset)

    def layout_template(self, *, template_id):
        return self._call("layout_template", template_id=template_id)

    def create_layout_template(self, *, name, copy_of=None):
        return self._call("create_layout_template", name=name, copy_of=copy_of)

    def update_layout_template(self, *, template_id, name=None, is_default=None, order=None, panels=None):
        return self._call("update_layout_template", template_id=template_id, name=name, is_default=is_default,
                          order=order, panels=panels)

    def delete_layout_template(self, *, template_id):
        return self._call("delete_layout_template", template_id=template_id)

    def choose_layout_template(self, *, ticker, template_id):
        return self._call("choose_layout_template", ticker=ticker, template_id=template_id)

    def save_layout_as_template(self, *, ticker, name):
        return self._call("save_layout_as_template", ticker=ticker, name=name)

    def save_section(self, *, company, key, body):
        return self._call("save_section", company=company, key=key, body=body)

    def save_judgment(self, *, company, target, level, text, sources):
        return self._call("save_judgment", company=company, target=target, level=level, text=text, sources=sources)

    def confirm_judgment(self, *, company, target):
        return self._call("confirm_judgment", company=company, target=target)

    def read_research(self, *, company, include_text, limit, offset):
        return self._call("read_research", company=company, include_text=include_text, limit=limit, offset=offset)

    def read_research_item(self, *, company, item):
        return self._call("read_research_item", company=company, item=item)

    def save_verdict(self, *, company, business_fundamentals, management, body):
        return self._call("save_verdict", company=company, business_fundamentals=business_fundamentals,
                          management=management, body=body)

    def read_verdict(self, *, company):
        return self._call("read_verdict", company=company)

    def define_kpi(self, *, company, name, label, meaning, unit, period_type, where_reported):
        return self._call("define_kpi", company=company, name=name, label=label, meaning=meaning, unit=unit,
                          period_type=period_type, where_reported=where_reported)

    def record_kpi_value(self, *, company, name, period, number_as_written, scale, document, passage, scale_passage):
        return self._call("record_kpi_value", company=company, name=name, period=period,
                          number_as_written=number_as_written, scale=scale, document=document, passage=passage,
                          scale_passage=scale_passage)

    def read_kpis_by_rule(self, *, company):
        return self._call("read_kpis_by_rule", company=company)

    def list_kpis(self, *, company, limit, offset):
        return self._call("list_kpis", company=company, limit=limit, offset=offset)

    def preview_quarter_update(self, *, ticker):
        return self._call("preview_quarter_update", ticker=ticker)

    def view_document(self, *, company, path):
        return self._call("view_document", company=company, path=path)

    def list_documents(self, *, company, kind, limit, offset):
        return self._call("list_documents", company=company, kind=kind, limit=limit, offset=offset)

    def search_documents(self, *, company, query, kind, path, limit, offset):
        return self._call("search_documents", company=company, query=query, kind=kind, path=path,
                          limit=limit, offset=offset)

    def read_document(self, *, company, path, from_line, to_line):
        return self._call("read_document", company=company, path=path, from_line=from_line, to_line=to_line)

    def save_projection_tree(self, *, company, nodes, base_fiscal_year, values):
        return self._call("save_projection_tree", company=company, nodes=nodes, base_fiscal_year=base_fiscal_year,
                          values=values)

    def set_projection_values(self, *, company, case, values):
        return self._call("set_projection_values", company=company, case=case, values=values)

    def set_projection_reasoning(self, *, company, lens, rationale, basis):
        return self._call("set_projection_reasoning", company=company, lens=lens, rationale=rationale, basis=basis)

    def settle_projection(self, *, company):
        return self._call("settle_projection", company=company)

    def read_projection(self, *, company):
        return self._call("read_projection", company=company)

    def read_projection_tracking(self, *, company):
        return self._call("read_projection_tracking", company=company)

    def list_projections(self, *, query, case, status, min_return_pct, limit, offset):
        return self._call("list_projections", query=query, case=case, status=status,
                          min_return_pct=min_return_pct, limit=limit, offset=offset)

    def start_run(self, *, kind, company, request, budget_usd):
        return self._call("start_run", kind=kind, company=company, request=request, budget_usd=budget_usd)

    def run(self, *, run_id):
        return self._call("run", run_id=run_id)

    def list_runs(self, *, company, kind, active, limit, offset):
        return self._call("list_runs", company=company, kind=kind, active=active, limit=limit, offset=offset)

    def list_run_kinds(self):
        return self._call("list_run_kinds")

    def run_events(self, *, run_id, after, limit):
        return self._call("run_events", run_id=run_id, after=after, limit=limit)

    def cancel_run(self, *, run_id):
        return self._call("cancel_run", run_id=run_id)

    def read_usage(self, *, company, limit, offset):
        return self._call("read_usage", company=company, limit=limit, offset=offset)

    def continue_run(self, *, run_id, budget_usd):
        return self._call("continue_run", run_id=run_id, budget_usd=budget_usd)

    def send_message(self, *, company, text, follow_up_to, scope):
        return self._call("send_message", company=company, text=text, follow_up_to=follow_up_to, scope=scope)

    def retry_message(self, *, company, message_id):
        return self._call("retry_message", company=company, message_id=message_id)

    def thread(self, *, company, search, limit, offset, scope):
        return self._call("thread", company=company, scope=scope, search=search, limit=limit, offset=offset)


@dataclass(frozen=True)
class FakeOperations:
    collection: RecordingOperations
    companies: RecordingOperations
    figures: RecordingOperations
    explanations: RecordingOperations
    panels: RecordingOperations
    research: RecordingOperations
    projections: RecordingOperations
    documents: RecordingOperations
    runs: RecordingOperations
    kpis: RecordingOperations
    threads: RecordingOperations
    quarter_updates: RecordingOperations


def operations_with(**areas) -> FakeOperations:
    return FakeOperations(**{"collection": RecordingOperations(), "companies": RecordingOperations(),
                             "figures": RecordingOperations(), "explanations": RecordingOperations(),
                             "panels": RecordingOperations(), "research": RecordingOperations(),
                             "projections": RecordingOperations(),
                             "documents": RecordingOperations(),
                             "runs": RecordingOperations(), "kpis": RecordingOperations(),
                             "threads": RecordingOperations(), "quarter_updates": RecordingOperations(), **areas})
