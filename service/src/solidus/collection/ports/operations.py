from typing import Protocol

DEFAULT_ROWS = 200

class CollectionOperations(Protocol):
    def collect_company(self, *, ticker: str) -> dict: ...

    def collect_documents(self, *, ticker: str) -> dict: ...

    def collect_price(self, *, ticker: str) -> dict: ...

    def read_statement_as_filed(self, *, ticker: str, statement: str, fiscal_year: int) -> list[dict]: ...

    def read_gap_sources(self, *, ticker: str, group: str, offset: int) -> dict: ...

    def propose_mapping(
        self, *, ticker: str, line_item: str, expression: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None, company_only: bool = True,
    ) -> dict: ...

    def resolve_gap(
        self, *, ticker: str, line_item: str, fiscal_year: int, outcome: str, document: str,
        passage: str, number_as_written: str | None, scale: str | None, scale_passage: str | None,
    ) -> dict: ...

    def declare_not_reported(
        self, *, ticker: str, line_item: str,
        fiscal_year_from: int | None, fiscal_year_to: int | None,
    ) -> dict: ...

    def declare_no_breakdown(self, *, ticker: str, name: str) -> dict: ...

    def record_text_figure(
        self, *, ticker: str, name: str, period: str, number_as_written: str, scale: str,
        unit: str, document: str, passage: str, scale_passage: str | None,
    ) -> dict: ...

    def read_data(
        self, *, table: str, ticker: str | None, filters: dict | None, limit: int, offset: int,
    ) -> dict: ...

    def propose_breakdown(
        self, *, ticker: str, name: str, members: object,
        fiscal_year_from: int | None, fiscal_year_to: int | None, company_only: bool = True,
    ) -> dict: ...

    def read_table(self, *, company: str, table: str) -> dict: ...

    def save_web_document(self, *, ticker: str, url: str, name: str) -> dict: ...
