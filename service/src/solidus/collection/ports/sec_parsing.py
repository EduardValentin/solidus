from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from solidus.kernel.facade import (
    CalculationArc,
    Company,
    Fact,
    Filing,
    InsiderTransaction,
    InstanceFact,
    ListedCompany,
    Period,
    PresentationRow,
    StatementRef,
)


class UnknownTicker(LookupError):
    pass


class NoStructuredData(LookupError):
    pass


@dataclass(frozen=True)
class FilingFiles:
    instance: str
    presentation: str
    calculation: str | None
    labels: str
    summary: str
    inline: str | None = None


@dataclass(frozen=True)
class FilingDocument:
    name: str
    type: str
    description: str


class SecParsing(Protocol):
    def filing_html(self, content: bytes) -> str | None: ...
    def find_company(self, tickers_payload: dict, ticker: str) -> tuple[str, str]: ...
    def listed_companies(self, tickers_payload: dict) -> list[ListedCompany]: ...
    def parse_company(self, submissions: dict, ticker: str) -> Company: ...
    def parse_filings(self, submissions_or_page: dict) -> list[Filing]: ...
    def older_pages(self, submissions: dict, since: date) -> list[str]: ...
    def parse_company_facts(self, payload: dict, concepts: Collection[str] | None = None) -> list[Fact]: ...
    def parse_reported_fiscal_years(self, payload: dict) -> dict[str, int]: ...
    def locate_files(self, index: dict) -> FilingFiles: ...
    def parse_summary(self, xml: bytes, category: str = "Statements") -> list[StatementRef]: ...
    def inline_labels(self, xml: bytes, concepts: set[str]) -> dict[tuple[str, Period, float], str]: ...
    def parse_document_list(self, index_html: bytes) -> list[FilingDocument]: ...
    def parse_labels(self, xml: bytes) -> dict[str, str]: ...
    def parse_label_roles(self, xml: bytes) -> dict[str, dict[str, str]]: ...
    def parse_presentation(
        self, xml: bytes, labels: Mapping[str, str], label_roles: Mapping[str, Mapping[str, str]] | None = None
    ) -> list[PresentationRow]: ...
    def parse_calculation(self, xml: bytes) -> list[CalculationArc]: ...
    def parse_instance(self, xml: bytes) -> list[InstanceFact]: ...
    def parse_form4(self, xml: bytes) -> list[InsiderTransaction]: ...
    def parse_form4_issuer(self, xml: bytes) -> str: ...
    def split_annual_report(self, html: bytes) -> dict[str, str]: ...
