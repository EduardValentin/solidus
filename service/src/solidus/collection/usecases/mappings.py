from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import cached_property, partial

from solidus.collection.usecases.corrections import Corrections
from solidus.figures.facade import (
    verified_note,
    BalanceYear,
    concept_off_statement,
    conflicting_claims,
    Disagreement,
    first_disagreement,
    identity_arithmetic,
    IdentityArithmetic,
    ITEM_AGREEMENT_PREFIX,
    latest_filed_value,
    ProposedSource,
)
from solidus.kernel.facade import (
    concepts,
    ExpressionError,
    IDENTITIES,
    InvalidTicker,
    LineItem,
    LineItemMapping,
    LineItemValue,
    parse,
    REGISTRY,
    standard_concept,
    ticker_symbol,
)
from solidus.collection.ports.facade import DatabaseBusy
from solidus.collection.usecases.derivation import (
    CollectionFailed,
    derive_company,
    DerivedCompany,
    FOUND_STATUSES,
    write_derived,
    WriteRefused,
)
from solidus.collection.ports.facade import MAPPABLE_LINE_ITEMS
from solidus.collection.usecases.context import ServiceContext

AGENT_ORIGIN = "agent"
FAILED = "fail"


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
        return [year for year in self.derived.annual.fiscal_years if self.mapping.years.covers(year)]

    @cached_property
    def annual_values(self) -> list[LineItemValue]:
        return [v for v in self.derived.values if v.period_type == "FY" and v.fiscal_year in self.years]

    @property
    def proposed_values(self) -> dict[int, float]:
        return {
            v.fiscal_year: v.value for v in self.annual_values
            if v.line_item == self.mapping.line_item and v.value is not None
        }

    def figures(self, fiscal_year: int) -> dict[str, float]:
        return {
            v.line_item: v.value for v in self.annual_values
            if v.fiscal_year == fiscal_year and v.value is not None
        }

    @cached_property
    def labels(self) -> dict[str, str]:
        return {concept: self._label(concept) for concept in self.concepts}

    def _label(self, concept: str) -> str:
        filed = self.derived.filed_by_year
        for fiscal_year in sorted(filed, reverse=True):
            if note := verified_note(self.item, self.derived.annual_values, fiscal_year, concept):
                return note.row.label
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
    ticker: str,
    line_item: str,
    expression: str,
    fiscal_year_from: int | None = None,
    fiscal_year_to: int | None = None,
    company_only: bool = True,
) -> ProposalResult:
    try:
        ticker = ticker_symbol(ticker)
    except InvalidTicker as error:
        return _rejected([str(error)])
    mapping = LineItemMapping(line_item, expression, fiscal_year_from, fiscal_year_to, "proposal")
    malformed = _malformed(mapping)
    if malformed:
        return _rejected(malformed)
    terms = parse(expression)
    if len(terms) == 1 and terms[0].sign == 1:
        mapping = replace(mapping, expression=terms[0].concept,
                          company_only=company_only or not standard_concept(terms[0].concept))
    try:
        derived = derive_company(context, ticker=ticker, extra=Corrections(mappings=[mapping]))
    except CollectionFailed as failure:
        return _rejected([str(failure)])
    simulation = _Simulation(derived, mapping)
    labels = simulation.labels
    note_years = [year for year in simulation.years if verified_note(
        simulation.item, derived.annual_values, year, mapping.expression)]
    if note_years and note_years != simulation.years:
        return _rejected(["propose the note and statement years separately"], labels)
    mapping = replace(mapping, origin="agent_note" if note_years else AGENT_ORIGIN)
    reasons = mapping_refusals(mapping, derived)
    if reasons:
        return _rejected(reasons, labels)
    try:
        stored = write_derived(context, derived, save=Corrections(mappings=[mapping]),
                               refusal=partial(mapping_refusals, mapping))
    except WriteRefused as refused:
        return _rejected(refused.reasons, _Simulation(refused.derived, mapping).labels)
    except DatabaseBusy as error:
        return _rejected([str(error)], labels)
    except Exception as error:
        return _rejected([f"could not store the mapping: {type(error).__name__}: {error}"], labels)
    simulation = _Simulation(stored, mapping)
    return ProposalResult(True, [], simulation.proposed_values, simulation.labels)


def mapping_refusals(mapping: LineItemMapping, derived: DerivedCompany) -> list[str]:
    simulation = _Simulation(derived, mapping)
    for rule in _RULES:
        reasons = rule(simulation)
        if reasons:
            return reasons
    return []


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
    return not simulation.item.notes_allowed and concept_off_statement(simulation.item, statements, concept)


def _unsourced(simulation: _Simulation) -> list[str]:
    if not simulation.years:
        return ["the year range covers no collected fiscal year"]
    reasons = []
    statement = simulation.item.statement
    for concept in simulation.concepts:
        valued = simulation.derived.annual_values.values(concept)
        years = [y for y in simulation.years if concept != simulation.mapping.expression or
                 not verified_note(simulation.item, simulation.derived.annual_values, y, concept)]
        missing = [year for year in years if year not in valued]
        if missing:
            reasons.append(f"{concept} has no annual value in {_years(missing)}")
        off = [year for year in years if _off_statement(simulation, year, concept)]
        if off:
            reasons.append(f"{concept} is not on the {statement} statement in {_years(off)}")
    return reasons


def _double_claims(simulation: _Simulation) -> list[str]:
    if simulation.item.balance_side is None:
        return []
    years = [
        BalanceYear(year, simulation.derived.filed_by_year.get(year), simulation.derived.annual.period_end(year))
        for year in simulation.years
    ]
    conflicts = conflicting_claims(
        ProposedSource(simulation.mapping.line_item, simulation.concepts), years, simulation.annual_values)
    return [f"{concept} is already used by {other}" for concept, other in conflicts]


def _broken_identities(simulation: _Simulation) -> list[str]:
    line_item = simulation.mapping.line_item
    reasons = []
    for identity in IDENTITIES:
        if line_item != identity.total and line_item not in (name for _, name in identity.parts):
            continue
        failed = simulation.failed_years(identity.name)
        if failed:
            reason = f"{identity.name} fails in {_years(failed)}"
            arithmetic = identity_arithmetic(identity, simulation.figures(max(failed)))
            reasons.append(f"{reason}: {_arithmetic_sentence(arithmetic, max(failed))}" if arithmetic else reason)
    return reasons


def _arithmetic_sentence(arithmetic: IdentityArithmetic, fiscal_year: int) -> str:
    terms = []
    for each in arithmetic.terms:
        term = f"{each.name} {_number(each.value)}"
        terms.append(f"{'-' if each.sign < 0 else '+'} {term}" if terms or each.sign < 0 else term)
    return (f"in {fiscal_year} {arithmetic.total_name} is {_number(arithmetic.total)}, "
            f"but {' '.join(terms)} gives {_number(arithmetic.computed)}")


def _disagreements(simulation: _Simulation) -> list[str]:
    line_item = simulation.mapping.line_item
    failed = simulation.failed_years(f"{ITEM_AGREEMENT_PREFIX}{line_item}")
    if not failed:
        return []
    reason = f"{line_item} disagrees with the filed statement in {_years(failed)}"
    found = _first_disagreement(simulation, max(failed))
    if found is None:
        return [reason]
    return [f"{reason}: in {max(failed)} {found.concept} is {_number(found.stored)} in company facts "
            f"and {_number(found.filed)} in the filing"]


def _first_disagreement(simulation: _Simulation, fiscal_year: int) -> Disagreement | None:
    derived = simulation.derived
    period_end = derived.annual.period_end(fiscal_year)
    stored, filed = {}, {}
    for concept in simulation.concepts:
        stored_value = derived.annual_values.values(concept).get(fiscal_year)
        filed_value = latest_filed_value(derived.filed_by_year, simulation.item.statement, concept, fiscal_year,
                                         period_end)
        if stored_value is not None and filed_value is not None:
            stored[concept], filed[concept] = stored_value, filed_value
    return first_disagreement(simulation.concepts, stored, filed)


def _unresolved(simulation: _Simulation) -> list[str]:
    return [f"{value.line_item} in {value.fiscal_year}: {value.detail}" for value in simulation.annual_values
            if value.line_item == simulation.mapping.line_item and value.status not in FOUND_STATUSES]


_RULES: tuple[Callable[[_Simulation], list[str]], ...] = (
    _unsourced, _double_claims, _broken_identities, _disagreements, _unresolved,
)
