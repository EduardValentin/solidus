from collections.abc import Collection, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from types import MappingProxyType
from typing import Protocol

from solidus.kernel.facade import (
    Breakdown,
    BreakdownExample,
    BreakdownFigure,
    CheckResult,
    CollectedCompany,
    Company,
    Fact,
    FiledRow,
    GapEvidence,
    Filing,
    InsiderTransaction,
    KnownCompany,
    LineItemMapping,
    MappingExample,
    LineItemValue,
    MetricValue,
    NotReportedDeclaration,
    PriceQuote,
    SavedDocument,
    SegmentFigure,
    Split,
    StoredDocument,
    TextFigure,
    YearEndChange,
)
from solidus.collection.ports.errors import UnknownColumn, UnknownTable


@dataclass(frozen=True)
class ReadableTable:
    columns: tuple[str, ...]
    order: tuple[str, ...]


_LINE_ITEM_VALUE_COLUMNS = ("ticker", "line_item", "statement", "period_type", "fiscal_year", "fiscal_quarter",
                            "period_end", "value", "status", "expression", "detail")
_STATEMENT = ReadableTable(_LINE_ITEM_VALUE_COLUMNS, ("ticker", "fiscal_year", "line_item"))

READABLE_TABLES: Mapping[str, ReadableTable] = MappingProxyType({
    "companies": ReadableTable(
        ("ticker", "cik", "name", "fiscal_year_end", "collected_at", "favourite", "loaded_at", "refreshed_at",
         "sic"),
        ("ticker",)),
    "peer_links": ReadableTable(("ticker", "peer"), ("ticker", "peer")),
    "income_statement": _STATEMENT,
    "balance_sheet": _STATEMENT,
    "cash_flow": _STATEMENT,
    "quarters": ReadableTable(
        _LINE_ITEM_VALUE_COLUMNS, ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "line_item")),
    "metrics": ReadableTable(
        ("ticker", "metric", "period_type", "fiscal_year", "fiscal_quarter", "value", "inputs",
         "inputs_not_reported"),
        ("ticker", "fiscal_year", "fiscal_quarter", "period_type", "metric")),
    "segments": ReadableTable(
        ("ticker", "accession", "concept", "concept_label", "dimensions", "member_labels", "period_start",
         "period_end", "value"),
        ("ticker", "accession", "concept")),
    "filed_statement": ReadableTable(
        ("ticker", "fiscal_year", "accession", "statement", "position", "depth", "concept", "label", "is_total",
         "period_start", "period_end", "value", "negated", "unit"),
        ("ticker", "accession", "statement", "position", "period_end")),
    "mappings": ReadableTable(
        ("ticker", "line_item", "expression", "fiscal_year_from", "fiscal_year_to", "origin", "company_only"), ("ticker",)),
    "declarations": ReadableTable(
        ("ticker", "line_item", "fiscal_year_from", "fiscal_year_to"),
        ("ticker", "line_item", "fiscal_year_from", "fiscal_year_to")),
    "no_breakdown_declarations": ReadableTable(("ticker", "name"), ("ticker", "name")),
    "breakdowns": ReadableTable(
        ("ticker", "name", "line_item", "members", "fiscal_year_from", "fiscal_year_to", "company_only"), ("ticker",)),
    "breakdown_figures": ReadableTable(
        ("ticker", "breakdown", "member", "position", "fiscal_year", "period_end", "value", "share_pct",
         "growth_pct"),
        ("ticker", "breakdown", "fiscal_year", "position")),
    "checks": ReadableTable(("ticker", "name", "fiscal_year", "status", "detail"), ("ticker", "name", "fiscal_year")),
    "insider_transactions": ReadableTable(
        ("ticker", "accession", "form", "insider", "role", "date", "code", "direction", "shares", "price",
         "open_market"),
        ("ticker", "date", "insider", "code", "shares", "accession", "price")),
    "documents": ReadableTable(
        ("ticker", "kind", "accession", "period_end", "path", "url", "saved_at"), ("ticker", "path")),
    "text_figures": ReadableTable(
        ("ticker", "name", "period", "value", "unit", "document", "passage", "passage_sha256", "source_url",
         "saved_at"),
        ("ticker", "name", "period")),
    "price_history": ReadableTable(("ticker", "source", "history"), ("ticker",)),
    "price": ReadableTable(("ticker", "as_of", "close", "source"), ("ticker",)),
    "year_end_changes": ReadableTable(
        ("ticker", "year_before", "ended", "year_after", "started", "ended_after"), ("ticker", "year_after")),
    "filings": ReadableTable(
        ("ticker", "accession", "form", "filed", "period_end", "primary_document", "items"),
        ("ticker", "filed", "accession")),
    "facts": ReadableTable(
        ("ticker", "concept", "unit", "period_start", "period_end", "value", "accession", "form", "filed"),
        ("ticker", "concept", "period_end", "filed", "period_start", "unit", "accession", "value")),
    "splits": ReadableTable(("ticker", "date", "ratio"), ("ticker", "date")),
})


def readable_table(name: str) -> ReadableTable:
    if name not in READABLE_TABLES:
        raise UnknownTable(f"{name} is not a table; use one of {', '.join(READABLE_TABLES)}")
    return READABLE_TABLES[name]


def check_columns(name: str, columns: Iterable[str]) -> None:
    known = readable_table(name).columns
    unknown = [column for column in columns if column not in known]
    if unknown:
        raise UnknownColumn(f"{name} has no column {unknown[0]}")


class StoreReader(Protocol):
    def transaction(self) -> AbstractContextManager[None]: ...

    def close(self) -> None: ...

    def calculation_parents(self, ticker: str, accession: str, statement: str) -> dict[str, str]: ...

    def breakdown_examples(self, ticker: str) -> set[BreakdownExample]: ...

    def mapping_examples(self, ticker: str) -> set[MappingExample]: ...

    def mappings(self, ticker: str) -> list[LineItemMapping]: ...

    def gap_evidence(self, ticker: str) -> list[GapEvidence]: ...

    def declarations(self, ticker: str) -> list[NotReportedDeclaration]: ...

    def breakdowns(self, ticker: str) -> list[Breakdown]: ...

    def no_breakdown_declarations(self, ticker: str) -> list[str]: ...

    def peers(self, ticker: str) -> list[str]: ...

    def companies(self) -> list[CollectedCompany]: ...

    def known_companies(self) -> list[KnownCompany]: ...

    def known_company(self, ticker: str) -> KnownCompany | None: ...

    def line_item_values(self, ticker: str, fiscal_year: int | None = None) -> list[LineItemValue]: ...

    def metrics(self, ticker: str) -> list[MetricValue]: ...

    def year_end_changes(self, ticker: str) -> list[YearEndChange]: ...

    def filings(self, ticker: str) -> list[Filing]: ...

    def filed_rows_by_accession(self, ticker: str, statement: str, fiscal_year: int,
                                period_end: date) -> dict[str, list[FiledRow]]: ...

    def filed_rows(self, ticker: str, accession: str, statement: str) -> list[FiledRow]: ...

    def segments(self, ticker: str, accession: str) -> list[SegmentFigure]: ...

    def labels(self, ticker: str) -> dict[str, str]: ...

    def breakdown_figures(self, ticker: str) -> list[BreakdownFigure]: ...

    def insider_transactions(self, ticker: str) -> list[InsiderTransaction]: ...

    def text_figures(self, ticker: str) -> list[TextFigure]: ...

    def documents_at(self, path: str) -> list[SavedDocument]: ...

    def documents(self, ticker: str) -> list[StoredDocument]: ...

    def annual_shares(self, ticker: str) -> list[LineItemValue]: ...

    def price_history(self, ticker: str) -> dict | None: ...

    def price(self, ticker: str) -> PriceQuote | None: ...

    def splits(self, ticker: str) -> list[Split]: ...


class Store(StoreReader, Protocol):
    def upsert_company(self, company: Company, collected_at: datetime) -> None: ...

    def register_company(self, company: Company) -> None: ...

    def mark_favourite(self, ticker: str) -> None: ...

    def unmark_favourite(self, ticker: str) -> None: ...

    def mark_loaded(self, ticker: str, at: datetime) -> None: ...

    def lock_company(self, ticker: str) -> None: ...

    def link_peer(self, ticker: str, peer: str) -> None: ...

    def unlink_peer(self, ticker: str, peer: str) -> None: ...

    def replace_filings(self, ticker: str, filings: Sequence[Filing]) -> None: ...

    def replace_facts(self, ticker: str, facts: Sequence[Fact]) -> None: ...

    def replace_filed_rows(self, ticker: str, fiscal_year: int, accession: str, rows: Sequence[FiledRow]) -> None: ...

    def replace_segments(self, ticker: str, accession: str, figures: Sequence[SegmentFigure]) -> None: ...

    def replace_calculation_parents(self, ticker: str, accession: str,
                                    parents: Mapping[str, Mapping[str, str]]) -> None: ...

    def prune_filed(self, ticker: str, keep_accessions: Collection[str]) -> None: ...

    def replace_values(self, ticker: str, values: Sequence[LineItemValue]) -> None: ...

    def replace_metrics(self, ticker: str, metrics: Sequence[MetricValue]) -> None: ...

    def replace_year_end_changes(self, ticker: str, changes: Sequence[YearEndChange]) -> None: ...

    def replace_checks(self, ticker: str, checks: Sequence[CheckResult]) -> None: ...

    def replace_mappings(self, ticker: str, line_item: str, mappings: Sequence[LineItemMapping]) -> None: ...

    def save_gap_evidence(self, ticker: str, evidence: GapEvidence) -> None: ...

    def add_declaration(self, ticker: str, declaration: NotReportedDeclaration) -> None: ...

    def add_no_breakdown_declaration(self, ticker: str, name: str) -> None: ...

    def remove_no_breakdown_declaration(self, ticker: str, name: str) -> None: ...

    def replace_breakdowns(self, ticker: str, name: str, breakdowns: Sequence[Breakdown]) -> None: ...

    def replace_breakdown_figures(self, ticker: str, figures: Sequence[BreakdownFigure]) -> None: ...

    def replace_insider_transactions(self, ticker: str, rows: Sequence[InsiderTransaction]) -> None: ...

    def add_document(self, ticker: str, kind: str, accession: str, period_end: date | None, path: str, *,
                     url: str | None = None, saved_at: datetime | None = None) -> None: ...

    def add_text_figure(self, ticker: str, figure: TextFigure) -> None: ...

    def set_price_history(self, ticker: str, source: str, history: dict) -> None: ...

    def set_price(self, ticker: str, as_of: date, close: float, source: str) -> None: ...

    def replace_splits(self, ticker: str, splits: Sequence[Split]) -> None: ...



class Storage(Protocol):
    def open(self) -> Store: ...

    def open_read_only(self) -> StoreReader: ...


class RawTables(Protocol):
    def check_table(self, table: str) -> None: ...

    def rows(self, table: str, ticker: str | None, filters: Mapping[str, object]) -> list[dict]: ...
