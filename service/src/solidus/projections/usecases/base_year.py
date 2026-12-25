from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.companies.ports.facade import NotFound
from solidus.figures.facade import ANNUAL_REPORT_FORM, is_split_restatement
from solidus.kernel.facade import (
    FigureAddress,
    FigureSeries,
    Filing,
    LineItemValue,
    PriceQuote,
    PROJECTED_YEARS,
    ProjectionNode,
    Split,
)
from solidus.projections.ports.facade import ReportedFigures

ANNUAL = "FY"
ANNUAL_REPORT_FORMS = (ANNUAL_REPORT_FORM, f"{ANNUAL_REPORT_FORM}/A")

SeriesByAddress = Mapping[FigureAddress, FigureSeries | None]


@dataclass(frozen=True)
class ReportedCompany:
    ticker: str
    price: PriceQuote | None
    annual_values: Sequence[LineItemValue]
    splits: Sequence[Split]
    filings: Sequence[Filing]


def read_company(storage: Storage, ticker: str) -> ReportedCompany:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        _refuse_unloaded(reader, ticker)
        annual = [row for row in reader.line_item_values(ticker) if row.period_type == ANNUAL]
        return ReportedCompany(ticker, reader.price(ticker), annual, reader.splits(ticker), reader.filings(ticker))


def company_names(storage: Storage) -> dict[str, str]:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        return {known.company.ticker: known.company.name for known in reader.known_companies()}


def require_loaded(storage: Storage, ticker: str) -> None:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        _refuse_unloaded(reader, ticker)


def _refuse_unloaded(reader: StoreReader, ticker: str) -> None:
    known = reader.known_company(ticker)
    if known is None or known.loaded_at is None:
        raise NotFound(f"{ticker} is not loaded")


def projected_years(base_fiscal_year: int) -> range:
    return range(base_fiscal_year + 1, base_fiscal_year + PROJECTED_YEARS + 1)


def choose_base_year(company: ReportedCompany, given: int | None, stored: int | None) -> tuple[int | None, list[str]]:
    if given is None and stored is not None:
        return stored, []
    years = [row.fiscal_year for row in company.annual_values if row.line_item == "revenue" and row.value is not None]
    if not years:
        return given, [f"{company.ticker} has no annual revenue; collect it with collect_company"]
    if given is None:
        return max(years), []
    if given in years:
        return given, []
    return given, [f"{company.ticker} has no annual revenue for FY{given}; "
                   f"use a fiscal year from FY{min(years)} to FY{max(years)}"]


def price_problems(company: ReportedCompany) -> list[str]:
    if company.price is not None:
        return []
    return [f"{company.ticker} has no closing price; collect it with collect_price"]


def split_problems(company: ReportedCompany, base_fiscal_year: int) -> list[str]:
    shares = next((row for row in company.annual_values
                   if (row.line_item, row.fiscal_year) == ("diluted_shares", base_fiscal_year)), None)
    if shares is None or shares.value is None or is_split_restatement(shares.detail):
        return []
    filed = [filing.filed for filing in company.filings
             if filing.form in ANNUAL_REPORT_FORMS and filing.period_end == shares.period_end]
    cutoff = min(filed, default=shares.period_end)
    later = [split.date for split in company.splits if split.date > cutoff]
    if not later:
        return []
    return [f"{company.ticker}'s share count for FY{base_fiscal_year} is from before the share split of "
            f"{min(later).isoformat()}; collect again after the next quarterly filing"]


def tracked_series(figures: ReportedFigures, nodes: Iterable[ProjectionNode]) -> SeriesByAddress:
    addresses = dict.fromkeys(node.reported for node in nodes if names_reported_figure(node))
    return {address: figures.series(address) for address in addresses}


def missing_figure_problems(company: ReportedCompany, nodes: Iterable[ProjectionNode],
                            series: SeriesByAddress) -> list[str]:
    return [
        f"{node.name} is tracked against {node.reported.source}/{node.reported.name} {node.reported.period_type}, "
        f"which {company.ticker} does not have"
        for node in nodes if names_reported_figure(node) and series[node.reported] is None
    ]


def base_values(nodes: Iterable[ProjectionNode], series: SeriesByAddress, base_fiscal_year: int) -> dict[str, float]:
    values = {node.name: _base_value(node, series, base_fiscal_year) for node in nodes}
    return {name: value for name, value in values.items() if value is not None}


def names_reported_figure(node: ProjectionNode) -> bool:
    return node.reported is not None and node.reported.source != "projection"


def _base_value(node: ProjectionNode, series: SeriesByAddress, base_fiscal_year: int) -> float | None:
    found = series.get(node.reported) if names_reported_figure(node) else None
    if found is None or found.address.period_type != ANNUAL:
        return node.base_value
    reported = (point.value for point in found.points if point.fiscal_year == base_fiscal_year)
    return next((value for value in reported if value is not None), node.base_value)
