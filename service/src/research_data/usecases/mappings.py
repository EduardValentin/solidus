from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cached_property

from research_data.aggregate.checks import (
    AGREEMENT_TOLERANCE,
    BALANCE,
    FOUND_STATUSES,
    ITEM_AGREEMENT_PREFIX,
    latest_filed_value,
    valued_balance_leaves,
)
from research_data.aggregate.mapping import COVER_STATEMENT
from research_data.domain.expressions import ExpressionError, concepts
from research_data.domain.line_items import IDENTITIES, REGISTRY, Identity, LineItem
from research_data.domain.records import LineItemMapping, LineItemValue
from research_data.domain.tickers import InvalidTicker, ticker_symbol
from research_data.usecases.collect_company import CollectionFailed, DerivedCompany, derive_company, write_derived
from research_data.usecases.context import ServiceContext

AGENT_ORIGIN = "agent"
FAILED = "fail"
MAPPABLE_LINE_ITEMS = tuple(name for name, item in REGISTRY.items() if item.statement != COVER_STATEMENT)


@dataclass(frozen=True)
class ProposalResult:
    accepted: bool
    reasons: list[str]
    values: dict[int, float]
    labels: dict[str, str]

    def to_dict(self) -> dict:
        return {"accepted": self.accepted, "reasons": list(self.reasons),
                "values": {str(year): value for year, value in self.values.items()},
                "labels": dict(self.labels)}


@dataclass(frozen=True)
class _Simulation:
    derived: DerivedCompany
    mapping: LineItemMapping

    @property
    def item(self) -> LineItem:
        return REGISTRY[self.mapping.line_item]

    @cached_property
    def concepts(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(concepts(self.mapping.expression)))

    @cached_property
    def years(self) -> list[int]:
        start, end = self.mapping.fiscal_year_from, self.mapping.fiscal_year_to
        return [
            year for year in self.derived.annual.fiscal_years
            if (start is None or start <= year) and (end is None or year <= end)
        ]

    @cached_property
    def annual_values(self) -> list[LineItemValue]:
        return [v for v in self.derived.values if v.period_type == "FY" and v.fiscal_year in self.years]

    @property
    def proposed_values(self) -> dict[int, float]:
        return {
            v.fiscal_year: v.value for v in self.annual_values
            if v.line_item == self.mapping.line_item and v.value is not None
        }

    def figure(self, line_item: str, fiscal_year: int) -> float | None:
        return next(
            (v.value for v in self.annual_values if v.line_item == line_item and v.fiscal_year == fiscal_year),
            None,
        )

    @cached_property
    def labels(self) -> dict[str, str]:
        return {concept: self._label(concept) for concept in self.concepts}

    def _label(self, concept: str) -> str:
        filed = self.derived.filed_by_year
        for fiscal_year in sorted(filed, reverse=True):
            rows = filed[fiscal_year].rows
            for statement in sorted(rows, key=lambda name: name != self.item.statement):
                label = next((row.label for row in rows[statement] if row.concept == concept), None)
                if label is not None:
                    return label
        return ""

    def failed_years(self, check_name: str) -> list[int]:
        return [
            check.fiscal_year for check in self.derived.checks
            if check.name == check_name and check.status == FAILED and check.fiscal_year in self.years
        ]


def propose_mapping(
    context: ServiceContext,
    *,
    subject: str,
    ticker: str,
    line_item: str,
    expression: str,
    fiscal_year_from: int | None = None,
    fiscal_year_to: int | None = None,
) -> ProposalResult:
    try:
        subject, ticker = ticker_symbol(subject), ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected([str(error)])
    mapping = LineItemMapping(line_item, expression, fiscal_year_from, fiscal_year_to, AGENT_ORIGIN)
    malformed = _malformed(mapping)
    if malformed:
        return _rejected(malformed)
    try:
        derived = derive_company(context, subject=subject, ticker=ticker, extra_mappings=[mapping])
    except CollectionFailed as failure:
        return _rejected([str(failure)])
    simulation = _Simulation(derived, mapping)
    for rule in _RULES:
        reasons = rule(simulation)
        if reasons:
            return _rejected(reasons, simulation.labels)
    try:
        write_derived(context, subject, derived, save_mapping=mapping)
    except Exception as error:
        return _rejected([f"could not store the mapping: {type(error).__name__}: {error}"], simulation.labels)
    return ProposalResult(True, [], simulation.proposed_values, simulation.labels)


def _rejected(reasons: list[str], labels: dict[str, str] | None = None) -> ProposalResult:
    return ProposalResult(False, reasons, {}, labels or {})


def _years(years: Iterable[int]) -> str:
    return ", ".join(str(year) for year in sorted(years))


def _malformed(mapping: LineItemMapping) -> list[str]:
    reasons = []
    if mapping.line_item not in REGISTRY:
        reasons.append(f"{mapping.line_item} is not a line item")
    elif mapping.line_item not in MAPPABLE_LINE_ITEMS:
        reasons.append(f"{mapping.line_item} comes from the filing cover page and cannot be mapped")
    try:
        concepts(mapping.expression)
    except ExpressionError:
        reasons.append("the expression is not a signed sum of tags")
    start, end = mapping.fiscal_year_from, mapping.fiscal_year_to
    if start is not None and end is not None and start > end:
        reasons.append("fiscal_year_from is after fiscal_year_to")
    return reasons


def _number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.10f}".rstrip("0")


def _off_statement(simulation: _Simulation, fiscal_year: int, concept: str) -> bool:
    statements = simulation.derived.filed_by_year.get(fiscal_year)
    statement = simulation.item.statement
    if simulation.item.notes_allowed or statements is None or statement not in statements.rows:
        return False
    return concept not in statements.concepts(statement)


def _unsourced(simulation: _Simulation) -> list[str]:
    if not simulation.years:
        return ["the year range covers no collected fiscal year"]
    reasons = []
    statement = simulation.item.statement
    for concept in simulation.concepts:
        valued = simulation.derived.annual.values(concept)
        missing = [year for year in simulation.years if year not in valued]
        if missing:
            reasons.append(f"{concept} has no annual value in {_years(missing)}")
        off = [year for year in simulation.years if _off_statement(simulation, year, concept)]
        if off:
            reasons.append(f"{concept} is not on the {statement} statement in {_years(off)}")
    return reasons


def _balance_claims(values: Iterable[LineItemValue], fiscal_year: int) -> dict[str, set[str]]:
    return {
        v.line_item: set(concepts(v.expression)) for v in values
        if v.fiscal_year == fiscal_year and v.status in FOUND_STATUSES and v.expression
        and REGISTRY[v.line_item].balance_side is not None
    }


def _double_claims(simulation: _Simulation) -> list[str]:
    if simulation.item.balance_side is None:
        return []
    line_item = simulation.mapping.line_item
    conflicts: set[tuple[str, str]] = set()
    for year in simulation.years:
        claims = _balance_claims(simulation.annual_values, year)
        if line_item not in claims:
            continue
        others = {item: claimed for item, claimed in claims.items() if item != line_item}
        statements = simulation.derived.filed_by_year.get(year)
        for leaf in valued_balance_leaves(statements, simulation.derived.annual.period_end(year)):
            path = {leaf, *statements.ancestors(BALANCE, leaf)}
            conflicts.update(
                (concept, other)
                for concept in simulation.concepts if concept in path
                for other, claimed in others.items() if claimed & path
            )
    order = simulation.concepts
    return [
        f"{concept} is already used by {other}"
        for concept, other in sorted(conflicts, key=lambda pair: (order.index(pair[0]), pair[1]))
    ]


def _broken_identities(simulation: _Simulation) -> list[str]:
    line_item = simulation.mapping.line_item
    reasons = []
    for identity in IDENTITIES:
        if line_item != identity.total and line_item not in (name for _, name in identity.parts):
            continue
        failed = simulation.failed_years(identity.name)
        if failed:
            reason = f"{identity.name} fails in {_years(failed)}"
            arithmetic = _identity_arithmetic(simulation, identity, max(failed))
            reasons.append(f"{reason}: {arithmetic}" if arithmetic else reason)
    return reasons


def _identity_arithmetic(simulation: _Simulation, identity: Identity, fiscal_year: int) -> str | None:
    participants = [identity.total, *(name for _, name in identity.parts)]
    if any(simulation.figure(name, fiscal_year) is None for name in participants):
        return None
    total = simulation.figure(identity.total, fiscal_year)
    terms = []
    computed = 0.0
    for sign, name in identity.parts:
        value = simulation.figure(name, fiscal_year)
        computed += sign * value
        operator = "-" if sign < 0 else "+"
        term = f"{name} {_number(value)}"
        terms.append(f"{operator} {term}" if terms or sign < 0 else term)
    return (f"in {fiscal_year} {identity.total} is {_number(total)}, "
            f"but {' '.join(terms)} gives {_number(computed)}")


def _disagreements(simulation: _Simulation) -> list[str]:
    line_item = simulation.mapping.line_item
    failed = simulation.failed_years(f"{ITEM_AGREEMENT_PREFIX}{line_item}")
    if not failed:
        return []
    return [f"{line_item} disagrees with the filed statement in {_years(failed)}: "
            f"{_first_disagreement(simulation, max(failed))}"]


def _first_disagreement(simulation: _Simulation, fiscal_year: int) -> str:
    derived = simulation.derived
    period_end = derived.annual.period_end(fiscal_year)
    for concept in simulation.concepts:
        stored = derived.annual.values(concept).get(fiscal_year)
        filed = latest_filed_value(derived.filed_by_year, simulation.item.statement, concept, fiscal_year, period_end)
        if stored is not None and filed is not None and abs(stored - filed) >= AGREEMENT_TOLERANCE:
            return (f"in {fiscal_year} {concept} is {_number(stored)} in company facts "
                    f"and {_number(filed)} in the filing")
    raise AssertionError(f"value_agreement failed in {fiscal_year} without a disagreeing concept")


_RULES: tuple[Callable[[_Simulation], list[str]], ...] = (
    _unsourced, _double_claims, _broken_identities, _disagreements,
)
