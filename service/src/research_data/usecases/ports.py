from collections.abc import Collection, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import PurePath
from typing import Protocol

from research_data.domain.records import (
    Breakdown,
    BreakdownFigure,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    Filing,
    InsiderTransaction,
    LineItemMapping,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    PriceQuote,
    SavedDocument,
    SegmentFigure,
    Split,
    TextFigure,
)


class WorkspaceFiles(Protocol):
    def save(self, path: str, text: str) -> None: ...

    def read(self, path: str) -> bytes: ...

    def size(self, path: str) -> int | None: ...

    def resolved(self, path: str) -> str | None: ...

    def files_under(self, folder: str, suffix: str) -> list[str]: ...


class UnknownTable(ValueError):
    pass


class SchemaMismatch(Exception):
    pass


class NotAResearchDatabase(SchemaMismatch):
    def __init__(self, path: PurePath) -> None:
        super().__init__(f"this file is not a readable research database: {path.as_posix()}")


class UnknownColumn(ValueError):
    pass


class DatabaseBusy(Exception):
    def __init__(self) -> None:
        super().__init__("another operation is writing to this database; try again shortly")


class Store(Protocol):
    def transaction(self) -> AbstractContextManager[None]: ...

    def close(self) -> None: ...

    def upsert_company(self, company: Company, role: str, collected_at: datetime) -> None: ...

    def replace_filings(self, ticker: str, filings: Sequence[Filing]) -> None: ...

    def replace_facts(self, ticker: str, facts: Sequence[Fact]) -> None: ...

    def replace_filed_rows(self, ticker: str, fiscal_year: int, accession: str, rows: Sequence[FiledRow]) -> None: ...

    def replace_segments(self, ticker: str, accession: str, figures: Sequence[SegmentFigure]) -> None: ...

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None: ...

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]: ...

    def prune_filed(self, ticker: str, keep_accessions: Collection[str]) -> None: ...

    def replace_values(self, ticker: str, values: Sequence[LineItemValue]) -> None: ...

    def replace_metrics(self, ticker: str, metrics: Sequence[MetricValue]) -> None: ...

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None: ...

    def mappings(self, ticker: str) -> list[LineItemMapping]: ...

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None: ...

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]: ...

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None: ...

    def breakdowns(self, ticker: str) -> list[Breakdown]: ...

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None: ...

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None: ...

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None: ...

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None: ...

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None: ...

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None: ...

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None: ...

    def companies(self) -> list[CollectedCompany]: ...

    def line_item_values(self, ticker: str, fiscal_year: int | None = None) -> list[LineItemValue]: ...

    def metrics(self, ticker: str) -> list[MetricValue]: ...

    def filings(self, ticker: str) -> list[Filing]: ...

    def filed_rows_by_accession(self, ticker: str, statement: str, fiscal_year: int,
                                period_end: date) -> dict[str, list[FiledRow]]: ...

    def filed_rows(self, ticker: str, accession: str, statement: str) -> list[FiledRow]: ...

    def labels(self, ticker: str) -> dict[str, str]: ...

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]: ...

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]: ...

    def text_figures(self) -> list[TextFigure]: ...

    def documents_at(self, path: str) -> list[SavedDocument]: ...


class Storage(Protocol):
    def open(self, subject: str) -> Store: ...

    def open_read_only(self, subject: str) -> Store: ...

    def holds(self, subject: str) -> bool: ...

    def subjects(self) -> list[str]: ...


class RawTables(Protocol):
    def check_table(self, table: str) -> None: ...

    def rows(self, subject: str, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]: ...


class SecUnavailable(Exception):
    def __init__(self, status: int, url: str) -> None:
        super().__init__(
            f"SEC could not be reached for {url}" if status == 0 else f"SEC returned {status} for {url}"
        )
        self.status = status
        self.url = url


class SecSource(Protocol):
    def company_tickers(self) -> dict: ...
    def submissions(self, cik: str) -> dict: ...
    def submissions_page(self, name: str) -> dict: ...
    def company_facts(self, cik: str) -> dict: ...
    def filing_index(self, cik: str, accession: str) -> dict: ...
    def filing_file(self, cik: str, accession: str, name: str) -> bytes: ...


class PriceUnavailable(RuntimeError):
    def __init__(self, ticker: str, reason: str) -> None:
        super().__init__(f"price data for {ticker} is unavailable: {reason}")
        self.ticker = ticker
        self.reason = reason


class PriceSource(Protocol):
    def latest_close(self, ticker: str) -> PriceQuote: ...
    def splits(self, ticker: str) -> list[Split]: ...


@dataclass(frozen=True)
class WebPage:
    url: str
    content_type: str
    content: bytes


class WebUnavailable(Exception):
    pass


class WebSource(Protocol):
    def fetch(self, url: str) -> WebPage: ...
