from collections.abc import Callable
from dataclasses import dataclass

LISTS = {"read_statement_as_filed", "list_companies", "search_companies", "list_figures"}
PROJECTIONS = {"save_projection_tree", "set_projection_values", "settle_projection", "read_projection"}
PROJECTION_ANSWER = {
    "company": "MINI", "base_fiscal_year": 2026, "fiscal_years": [2027, 2028, 2029, 2030, 2031], "state": "proposed",
    "settled_at": None, "changed_at": "2026-12-21T08:00:00+00:00", "price": None, "price_as_of": None, "nodes": [],
    "derived": [], "base_year": {}, "cases": [], "warnings": [],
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

    def propose_mapping(self, *, ticker, line_item, expression, fiscal_year_from, fiscal_year_to):
        return self._call("propose_mapping", ticker=ticker, line_item=line_item,
                          expression=expression, fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

    def declare_not_reported(self, *, ticker, line_item, fiscal_year_from, fiscal_year_to):
        return self._call("declare_not_reported", ticker=ticker, line_item=line_item,
                          fiscal_year_from=fiscal_year_from, fiscal_year_to=fiscal_year_to)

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

    def save_projection_tree(self, *, company, nodes, base_fiscal_year, values):
        return self._call("save_projection_tree", company=company, nodes=nodes, base_fiscal_year=base_fiscal_year,
                          values=values)

    def set_projection_values(self, *, company, case, values):
        return self._call("set_projection_values", company=company, case=case, values=values)

    def settle_projection(self, *, company):
        return self._call("settle_projection", company=company)

    def read_projection(self, *, company):
        return self._call("read_projection", company=company)


@dataclass(frozen=True)
class FakeOperations:
    collection: RecordingOperations
    companies: RecordingOperations
    figures: RecordingOperations
    projections: RecordingOperations


def operations_with(**areas) -> FakeOperations:
    return FakeOperations(**{"collection": RecordingOperations(), "companies": RecordingOperations(),
                             "figures": RecordingOperations(),
                             "projections": RecordingOperations(), **areas})
