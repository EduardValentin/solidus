from collections.abc import Callable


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
        return [{"row": operation}] if operation == "read_statement_as_filed" else {"operation": operation}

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
