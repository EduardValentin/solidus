from typing import Protocol

DEFAULT_ROWS = 200


class CollectionOperations(Protocol):
    def collect_company(self, *, subject: str, ticker: str) -> dict: ...

    def collect_documents(self, *, subject: str, ticker: str) -> dict: ...

    def collect_price(self, *, subject: str, ticker: str) -> dict: ...

    def read_statement_as_filed(
        self, *, subject: str, ticker: str, statement: str, fiscal_year: int
    ) -> list[dict]: ...

    def propose_mapping(
        self, *, subject: str, ticker: str, line_item: str, expression: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict: ...

    def declare_not_reported(
        self, *, subject: str, ticker: str, line_item: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict: ...

    def record_text_figure(
        self, *, subject: str, ticker: str, name: str, period: str, number_as_written: str, scale: str,
        unit: str, document: str, passage: str, scale_passage: str | None,
    ) -> dict: ...

    def read_data(
        self, *, subject: str, table: str, ticker: str | None, filters: dict | None, limit: int, offset: int,
    ) -> dict: ...

    def propose_breakdown(
        self, *, subject: str, ticker: str, name: str, members: object,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict: ...

    def compute_projections(self, *, subject: str, case: str, stage: str, assumptions: object) -> dict: ...

    def read_table(self, *, subject: str, table: str) -> dict: ...

    def place_tables(self, *, subject: str, report: str) -> dict: ...

    def check_report(self, *, subject: str, report: str) -> dict: ...

    def save_web_document(self, *, subject: str, ticker: str, url: str, name: str) -> dict: ...

    def update_index(self) -> dict: ...
