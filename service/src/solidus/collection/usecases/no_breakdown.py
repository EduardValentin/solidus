from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass

from solidus.figures.facade import breakdown_candidate
from solidus.kernel.facade import Breakdown, BREAKDOWN_NAMES, InvalidTicker, ticker_symbol
from solidus.collection.ports.facade import DatabaseBusy
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.derivation import CollectionFailed, derive_company, DerivedCompany


@dataclass(frozen=True)
class NoBreakdownResult:
    accepted: bool
    reasons: list[str]
    name: str

    def to_dict(self) -> dict:
        return {"accepted": self.accepted, "reasons": list(self.reasons), "name": self.name}


def declare_no_breakdown(context: ServiceContext, *, ticker: str, name: str) -> NoBreakdownResult:
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected(name, [str(error)])
    if name not in BREAKDOWN_NAMES:
        return _rejected(name, [
            f"name {name} is not a breakdown name; use one of {', '.join(BREAKDOWN_NAMES)}"])
    try:
        derived = derive_company(context, ticker=ticker)
    except CollectionFailed as failure:
        return _rejected(name, [str(failure)])
    with closing(context.read_store()) as store:
        if store.known_company(ticker) is None:
            return _rejected(name, [f"{ticker} is not loaded; load it with request_load first"])
    reasons = [*_saved(ticker, name, derived.saved.breakdowns), *_settled(ticker, name, derived)]
    if reasons:
        return _rejected(name, reasons)
    try:
        with closing(context.store()) as store, store.transaction():
            store.lock_company(ticker)
            reasons = _saved(ticker, name, store.breakdowns(ticker))
            if reasons:
                return _rejected(name, reasons)
            store.add_no_breakdown_declaration(ticker, name)
    except DatabaseBusy as error:
        return _rejected(name, [str(error)])
    except Exception as error:
        return _rejected(name, [f"could not store the declaration: {type(error).__name__}: {error}"])
    return NoBreakdownResult(True, [], name)


def _saved(ticker: str, name: str, breakdowns: Iterable[Breakdown]) -> list[str]:
    if all(breakdown.name != name for breakdown in breakdowns):
        return []
    return [f"{ticker} has a saved breakdown named {name}; "
            "a company that reports one cannot be declared to report none"]


def _settled(ticker: str, name: str, derived: DerivedCompany) -> list[str]:
    reports = derived.segment_reports("revenue")
    latest = derived.annual.fiscal_years[-1]
    report = next((r for r in reports if r.fiscal_year == latest), None)
    statement = derived.filed_by_year.get(latest)
    if not report or not statement or not report.has_filed_total(statement.rows.get("income", [])):
        return [f"{ticker} needs a filed annual revenue source for fiscal {latest} to check {name}"]
    if breakdown_candidate(name, reports, derived.annual.fiscal_years, derived.saved.breakdown_examples) is None:
        return []
    return [f"the filed rows of {ticker} settle {name} by adding up to revenue; "
            "refresh the company and the service saves it"]


def _rejected(name: str, reasons: list[str]) -> NoBreakdownResult:
    return NoBreakdownResult(False, reasons, name)
