from collections.abc import Callable
from dataclasses import dataclass

from fakes.explanation_service import explained_figure, explanation_list

LISTS = {"read_statement_as_filed", "list_companies", "search_companies", "list_figures"}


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

    def propose_mapping(self, *, ticker, line_item, expression, fiscal_year_from, fiscal_year_to):
        return self._call("propose_mapping", ticker=ticker, line_item=line_item,
                          expression=expression, fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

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

    def propose_breakdown(self, *, ticker, name, members, fiscal_year_from, fiscal_year_to):
        return self._call("propose_breakdown", ticker=ticker, name=name, members=members,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def compute_projections(self, *, company, case, stage, assumptions):
        return self._call("compute_projections", company=company, case=case, stage=stage, assumptions=assumptions)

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

    def panel_data(self, *, ticker, panel_id, period_type, limit):
        return self._call("panel_data", ticker=ticker, panel_id=panel_id, period_type=period_type, limit=limit)

    def save_panel(self, *, ticker, panel):
        return self._call("save_panel", ticker=ticker, panel=panel)

    def replace_panel(self, *, ticker, panel_id, panel):
        return self._call("replace_panel", ticker=ticker, panel_id=panel_id, panel=panel)

    def remove_panel(self, *, ticker, panel_id):
        return self._call("remove_panel", ticker=ticker, panel_id=panel_id)


@dataclass(frozen=True)
class FakeOperations:
    collection: RecordingOperations
    companies: RecordingOperations
    figures: RecordingOperations
    explanations: RecordingOperations
    panels: RecordingOperations


def operations_with(**areas) -> FakeOperations:
    return FakeOperations(**{"collection": RecordingOperations(), "companies": RecordingOperations(),
                             "figures": RecordingOperations(), "explanations": RecordingOperations(),
                             "panels": RecordingOperations(), **areas})
