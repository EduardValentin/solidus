from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import Claim, claims_of, FOUND_STATUSES
from solidus.figures.filed_statements import FiledStatements, latest_filed_amounts
from solidus.kernel.facade import CheckResult, concepts, IDENTITIES, Identity, LineItemValue, REGISTRY

BALANCE = "balance"
CHECKED_STATEMENTS = ("income", BALANCE, "cash_flow")
COVERAGE = "balance_sheet_coverage"
VALUE_AGREEMENT = "value_agreement"
ITEM_AGREEMENT_PREFIX = f"{VALUE_AGREEMENT}:"
AGREEMENT_TOLERANCE = 0.5
IDENTITY_TOLERANCE = 0.001
DOES_NOT_ADD_UP = "does not add up"


@dataclass(frozen=True)
class IdentityTerm:
    name: str
    sign: int
    value: float


@dataclass(frozen=True)
class IdentityArithmetic:
    total_name: str
    total: float
    terms: tuple[IdentityTerm, ...]
    computed: float


@dataclass(frozen=True)
class ProposedSource:
    line_item: str
    concepts: Sequence[str]


@dataclass(frozen=True)
class Disagreement:
    concept: str
    stored: float
    filed: float


@dataclass(frozen=True)
class BalanceYear:
    fiscal_year: int
    statements: FiledStatements | None
    period_end: date


def valued_balance_leaves(statements: FiledStatements | None, period_end: date) -> list[str]:
    if statements is None or not statements.has_calculation or BALANCE not in statements.rows:
        return []
    return sorted(
        leaf for leaf in statements.leaves.get(BALANCE, ())
        if statements.value(BALANCE, leaf, period_end) not in (None, 0)
    )


def covering_line_items(
    values: Sequence[LineItemValue], statements: FiledStatements, fiscal_year: int, concept: str
) -> list[str]:
    claims = claims_of(values, fiscal_year=fiscal_year, statement=BALANCE, concept=concept,
                       ancestors=statements.ancestors(BALANCE, concept))
    return [claim.line_item for claim in claims if claim.on_balance_side]


def identity_arithmetic(identity: Identity, figures: Mapping[str, float]) -> IdentityArithmetic | None:
    participants = [identity.total, *(name for _, name in identity.parts)]
    if any(name not in figures for name in participants):
        return None
    terms = tuple(IdentityTerm(name, sign, figures[name]) for sign, name in identity.parts)
    return IdentityArithmetic(identity.total, figures[identity.total], terms,
                              sum(term.sign * term.value for term in terms))


def _disagrees(stored: float, filed: float) -> bool:
    return abs(stored - filed) >= AGREEMENT_TOLERANCE


def first_disagreement(
    concepts: Sequence[str], stored: Mapping[str, float], filed: Mapping[str, float],
) -> Disagreement | None:
    return next(
        (Disagreement(concept, stored[concept], filed[concept]) for concept in concepts
         if concept in stored and concept in filed and _disagrees(stored[concept], filed[concept])),
        None,
    )


def conflicting_claims(
    source: ProposedSource, years: Sequence[BalanceYear], values: Sequence[LineItemValue],
) -> list[tuple[str, str]]:
    conflicts: set[tuple[str, str]] = set()
    for year in years:
        conflicts |= _year_conflicts(source, year, values)
    return sorted(conflicts, key=lambda pair: (source.concepts.index(pair[0]), pair[1]))


def _year_conflicts(
    source: ProposedSource, year: BalanceYear, values: Sequence[LineItemValue],
) -> set[tuple[str, str]]:
    conflicts: set[tuple[str, str]] = set()
    for leaf in valued_balance_leaves(year.statements, year.period_end):
        ancestors = year.statements.ancestors(BALANCE, leaf)
        claims = [claim for claim in claims_of(values, fiscal_year=year.fiscal_year, statement=BALANCE,
                                               concept=leaf, ancestors=ancestors) if claim.on_balance_side]
        conflicts |= _conflicts_on_path(source, claims, {leaf, *ancestors})
    return conflicts


def _conflicts_on_path(source: ProposedSource, claims: Sequence[Claim], path: set[str]) -> set[tuple[str, str]]:
    if source.line_item not in (claim.line_item for claim in claims):
        return set()
    return {
        (concept, claim.line_item)
        for concept in source.concepts if concept in path
        for claim in claims if claim.line_item != source.line_item
    }


def _coverage(
    found: Sequence[LineItemValue], statements: FiledStatements | None, fiscal_year: int, period_end: date
) -> CheckResult:
    leaves = valued_balance_leaves(statements, period_end)
    if not leaves:
        return CheckResult(COVERAGE, fiscal_year, "not_checked", "")
    if any(len(statements.amounts(BALANCE, leaf, period_end)) > 1 for leaf in statements.leaves[BALANCE]):
        return CheckResult(COVERAGE, fiscal_year, "fail", "conflicting balance sheet amounts")
    unassigned: list[str] = []
    assigned_twice: list[str] = []
    for leaf in leaves:
        covering = covering_line_items(found, statements, fiscal_year, leaf)
        if not covering:
            unassigned.append(leaf)
        elif len(covering) > 1:
            assigned_twice.append(f"{leaf} ({', '.join(covering)})")
    parts = [
        f"{label}: {', '.join(entries)}"
        for label, entries in (("unassigned", unassigned), ("assigned twice", assigned_twice))
        if entries
    ]
    detail = "; ".join(parts)
    return CheckResult(COVERAGE, fiscal_year, "fail" if parts else "pass", detail, detail)


def _value_agreement(
    found: Sequence[LineItemValue], annual_values: AnnualValues, fiscal_year: int, period_end: date,
) -> list[CheckResult]:
    with_found_items: set[str] = set()
    compared: set[str] = set()
    failures: list[CheckResult] = []
    for item in found:
        statement = REGISTRY[item.line_item].statement
        if statement not in CHECKED_STATEMENTS:
            continue
        with_found_items.add(statement)
        disagreement_details: list[str] = []
        disagreeing_concepts: list[str] = []
        for concept in concepts(item.expression):
            if annual_values.from_filed_statement(concept):
                continue
            stored = annual_values.values(concept).get(fiscal_year)
            amounts = latest_filed_amounts(annual_values.filed, statement, concept, fiscal_year, period_end)
            if len(amounts) > 1:
                disagreement_details.append(f"{concept}: conflicting filed amounts {sorted(amounts)}")
                disagreeing_concepts.append(concept)
                continue
            if stored is None or not amounts:
                continue
            reported = amounts.pop()
            compared.add(statement)
            if _disagrees(stored, reported):
                disagreement_details.append(f"{concept}: stored {stored}, filed {reported}")
                disagreeing_concepts.append(concept)
        if disagreement_details:
            verb = "disagrees" if len(disagreeing_concepts) == 1 else "disagree"
            failures.append(CheckResult(
                f"{ITEM_AGREEMENT_PREFIX}{item.line_item}", fiscal_year, "fail", "; ".join(disagreement_details),
                f"{', '.join(disagreeing_concepts)} {verb} with the filed statement",
            ))
    uncompared = [statement for statement in CHECKED_STATEMENTS if statement in with_found_items - compared]
    not_compared = f"not compared: {', '.join(uncompared)}" if uncompared else ""
    if failures:
        failing = ", ".join(sorted(f.name.removeprefix(ITEM_AGREEMENT_PREFIX) for f in failures))
        detail = f"{failing}; {not_compared}" if not_compared else failing
        return [CheckResult(VALUE_AGREEMENT, fiscal_year, "fail", detail, detail), *failures]
    return [CheckResult(
        VALUE_AGREEMENT, fiscal_year, "pass" if compared else "not_checked", not_compared, not_compared)]


def identity_check(identity: Identity, figures: Mapping[str, float], fiscal_year: int) -> CheckResult:
    arithmetic = identity_arithmetic(identity, figures)
    if arithmetic is None:
        return CheckResult(identity.name, fiscal_year, "not_checked", "")
    total, computed = arithmetic.total, arithmetic.computed
    if abs(total - computed) <= IDENTITY_TOLERANCE * abs(total):
        return CheckResult(identity.name, fiscal_year, "pass", "")
    return CheckResult(identity.name, fiscal_year, "fail", f"{identity.total} {total} vs {computed}", DOES_NOT_ADD_UP)


def run_checks(
    *,
    values: Sequence[LineItemValue],
    annual_values: AnnualValues,
) -> list[CheckResult]:
    annual, filed = annual_values.annual, annual_values.filed
    results: list[CheckResult] = []
    for fiscal_year in annual.fiscal_years:
        year_values = [v for v in values if v.fiscal_year == fiscal_year]
        found = [v for v in year_values if v.status in FOUND_STATUSES]
        figures = {v.line_item: v.value for v in year_values if v.value is not None}
        period_end = annual.period_end(fiscal_year)
        results.append(_coverage(found, filed.get(fiscal_year), fiscal_year, period_end))
        results.extend(_value_agreement(found, annual_values, fiscal_year, period_end))
        results.extend(identity_check(identity, figures, fiscal_year) for identity in IDENTITIES)
    return sorted(results, key=lambda result: (result.fiscal_year, result.name))


def apply_check_failures(values: Sequence[LineItemValue], checks: Sequence[CheckResult]) -> list[LineItemValue]:
    failed = {
        (check.name.removeprefix(ITEM_AGREEMENT_PREFIX), check.fiscal_year): check.detail
        for check in checks
        if check.status == "fail" and check.name.startswith(ITEM_AGREEMENT_PREFIX)
    }
    return [
        replace(value, status="mismatch", value=None, detail=failed[key])
        if (key := (value.line_item, value.fiscal_year)) in failed else value
        for value in values
    ]
