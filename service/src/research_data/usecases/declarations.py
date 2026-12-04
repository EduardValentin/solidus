from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cached_property, partial

from research_data.aggregate.claims import COVER_STATEMENT, NOT_REPORTED
from research_data.aggregate.corrections import Corrections
from research_data.aggregate.not_reported import DECLARABLE_STATEMENTS, UNMAPPED
from research_data.domain.line_items import REGISTRY
from research_data.domain.records import LineItemValue, NotReportedDeclaration
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.errors import DatabaseBusy
from research_data.usecases.derivation import (
    FOUND_STATUSES,
    CollectionFailed,
    DerivedCompany,
    WriteRefused,
    derive_company,
    write_derived,
)
from research_data.usecases.context import ServiceContext

BALANCE_STATEMENT = "balance"
SOURCED_STATUSES = (*FOUND_STATUSES, "mismatch")
DECLARABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement in DECLARABLE_STATEMENTS)


@dataclass(frozen=True)
class DeclarationResult:
    accepted: bool
    reasons: list[str]
    fiscal_years: list[int]

    def to_dict(self) -> dict:
        return {"accepted": self.accepted, "reasons": list(self.reasons), "fiscal_years": list(self.fiscal_years)}


@dataclass(frozen=True)
class _Simulation:
    derived: DerivedCompany
    declaration: NotReportedDeclaration

    @cached_property
    def years(self) -> list[int]:
        return [year for year in self.derived.annual.fiscal_years if self.declaration.covers(year)]

    @cached_property
    def annual_values(self) -> list[LineItemValue]:
        return [
            v for v in self.derived.values
            if v.period_type == "FY" and v.line_item == self.declaration.line_item and v.fiscal_year in self.years
        ]

    def years_with_status(self, statuses: Iterable[str]) -> list[int]:
        return sorted(v.fiscal_year for v in self.annual_values if v.status in statuses)


def declare_not_reported(
    context: ServiceContext,
    *,
    ticker: str,
    line_item: str,
    fiscal_year_from: int | None = None,
    fiscal_year_to: int | None = None,
) -> DeclarationResult:
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected([str(error)])
    declaration = NotReportedDeclaration(line_item, fiscal_year_from, fiscal_year_to)
    malformed = _malformed(declaration)
    if malformed:
        return _rejected(malformed)
    try:
        derived = derive_company(context, ticker=ticker, extra=Corrections(declarations=[declaration]))
    except CollectionFailed as failure:
        return _rejected([str(failure)])
    reasons = _reasons_to_refuse(declaration, derived)
    if reasons:
        return _rejected(reasons)
    try:
        stored = write_derived(context, derived, save=Corrections(declarations=[declaration]),
                               refusal=partial(_reasons_to_refuse, declaration))
    except WriteRefused as refused:
        return _rejected(refused.reasons)
    except DatabaseBusy as error:
        return _rejected([str(error)])
    except Exception as error:
        return _rejected([f"could not store the declaration: {type(error).__name__}: {error}"])
    return DeclarationResult(True, [], _Simulation(stored, declaration).years_with_status([NOT_REPORTED]))


def _reasons_to_refuse(declaration: NotReportedDeclaration, derived: DerivedCompany) -> list[str]:
    simulation = _Simulation(derived, declaration)
    for rule in _RULES:
        reasons = rule(simulation)
        if reasons:
            return reasons
    return []


def _rejected(reasons: list[str]) -> DeclarationResult:
    return DeclarationResult(False, reasons, [])


def _years(years: Iterable[int]) -> str:
    return ", ".join(str(year) for year in sorted(years))


def _malformed(declaration: NotReportedDeclaration) -> list[str]:
    reasons = []
    line_item = declaration.line_item
    if line_item not in REGISTRY:
        reasons.append(f"{line_item} is not a line item")
    elif REGISTRY[line_item].statement == COVER_STATEMENT:
        reasons.append(f"{line_item} comes from the filing cover page and cannot be declared")
    elif REGISTRY[line_item].statement == BALANCE_STATEMENT and REGISTRY[line_item].balance_side is None:
        reasons.append(f"{line_item} is a balance-sheet total; propose a mapping for it instead")
    elif REGISTRY[line_item].statement == BALANCE_STATEMENT:
        reasons.append(f"{line_item} is a balance-sheet line item; the service marks it not reported itself once "
                       "every balance-sheet line is assigned")
    start, end = declaration.fiscal_year_from, declaration.fiscal_year_to
    if start is not None and end is not None and start > end:
        reasons.append("fiscal_year_from is after fiscal_year_to")
    return reasons


def _uncollected(simulation: _Simulation) -> list[str]:
    return [] if simulation.years else ["the year range covers no collected fiscal year"]


def _sourced(simulation: _Simulation) -> list[str]:
    sourced = simulation.years_with_status(SOURCED_STATUSES)
    if not sourced:
        return []
    return [f"{simulation.declaration.line_item} has a source in {_years(sourced)}; narrow the year range"]


def _still_unmapped(simulation: _Simulation) -> list[str]:
    unmapped = simulation.years_with_status([UNMAPPED])
    if not unmapped:
        return []
    latest = next(v for v in simulation.annual_values if v.fiscal_year == max(unmapped))
    return [f"{simulation.declaration.line_item} stays unmapped in {_years(unmapped)}: {latest.detail}"]


_RULES: tuple[Callable[[_Simulation], list[str]], ...] = (_uncollected, _sourced, _still_unmapped)
