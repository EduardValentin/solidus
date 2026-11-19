from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from functools import cache

from research_data.aggregate.annual import AnnualFacts
from research_data.aggregate.filed_statements import FiledStatements
from research_data.domain.expressions import concepts
from research_data.domain.line_items import IDENTITIES, REGISTRY, Identity
from research_data.domain.records import CheckResult, LineItemValue

BALANCE = "balance"
CHECKED_STATEMENTS = ("income", BALANCE, "cash_flow")
FOUND_STATUSES = ("resolved", "computed")
COVERAGE = "balance_sheet_coverage"
VALUE_AGREEMENT = "value_agreement"
ITEM_AGREEMENT_PREFIX = f"{VALUE_AGREEMENT}:"
AGREEMENT_TOLERANCE = 0.5
IDENTITY_TOLERANCE = 0.001

ConceptValues = Callable[[str], dict[int, float]]


def valued_balance_leaves(statements: FiledStatements | None, period_end: date) -> list[str]:
    if statements is None or not statements.has_calculation or BALANCE not in statements.rows:
        return []
    return sorted(
        leaf for leaf in statements.leaves.get(BALANCE, ())
        if statements.value(BALANCE, leaf, period_end) not in (None, 0)
    )


def _coverage(
    found: Sequence[LineItemValue], statements: FiledStatements | None, fiscal_year: int, period_end: date
) -> CheckResult:
    leaves = valued_balance_leaves(statements, period_end)
    if not leaves:
        return CheckResult(COVERAGE, fiscal_year, "not_checked", "")
    claims = {
        value.line_item: set(concepts(value.expression))
        for value in found if REGISTRY[value.line_item].balance_side is not None
    }
    unassigned: list[str] = []
    assigned_twice: list[str] = []
    for leaf in leaves:
        path = {leaf, *statements.ancestors(BALANCE, leaf)}
        covering = sorted(item for item, claimed in claims.items() if claimed & path)
        if not covering:
            unassigned.append(leaf)
        elif len(covering) > 1:
            assigned_twice.append(f"{leaf} ({', '.join(covering)})")
    parts = [
        f"{label}: {', '.join(entries)}"
        for label, entries in (("unassigned", unassigned), ("assigned twice", assigned_twice))
        if entries
    ]
    return CheckResult(COVERAGE, fiscal_year, "fail" if parts else "pass", "; ".join(parts))


def latest_filed_value(
    filed: Mapping[int, FiledStatements], statement: str, concept: str, fiscal_year: int, period_end: date
) -> float | None:
    for report_year in sorted((year for year in filed if year >= fiscal_year), reverse=True):
        value = filed[report_year].value(statement, concept, period_end)
        if value is not None:
            return value
    return None


def _value_agreement(
    found: Sequence[LineItemValue], values: ConceptValues, filed: Mapping[int, FiledStatements],
    fiscal_year: int, period_end: date,
) -> list[CheckResult]:
    with_found_items: set[str] = set()
    compared: set[str] = set()
    failures: list[CheckResult] = []
    for item in found:
        statement = REGISTRY[item.line_item].statement
        if statement not in CHECKED_STATEMENTS:
            continue
        with_found_items.add(statement)
        disagreements: list[str] = []
        for concept in concepts(item.expression):
            stored = values(concept).get(fiscal_year)
            reported = latest_filed_value(filed, statement, concept, fiscal_year, period_end)
            if stored is None or reported is None:
                continue
            compared.add(statement)
            if abs(stored - reported) >= AGREEMENT_TOLERANCE:
                disagreements.append(f"{concept}: stored {stored}, filed {reported}")
        if disagreements:
            failures.append(CheckResult(
                f"{ITEM_AGREEMENT_PREFIX}{item.line_item}", fiscal_year, "fail", "; ".join(disagreements),
            ))
    uncompared = [statement for statement in CHECKED_STATEMENTS if statement in with_found_items - compared]
    not_compared = f"not compared: {', '.join(uncompared)}" if uncompared else ""
    if failures:
        failing = ", ".join(sorted(f.name.removeprefix(ITEM_AGREEMENT_PREFIX) for f in failures))
        detail = f"{failing}; {not_compared}" if not_compared else failing
        return [CheckResult(VALUE_AGREEMENT, fiscal_year, "fail", detail), *failures]
    return [CheckResult(VALUE_AGREEMENT, fiscal_year, "pass" if compared else "not_checked", not_compared)]


def _identity(identity: Identity, figures: Mapping[str, float], fiscal_year: int) -> CheckResult:
    participants = [identity.total, *(name for _, name in identity.parts)]
    if any(name not in figures for name in participants):
        return CheckResult(identity.name, fiscal_year, "not_checked", "")
    total = figures[identity.total]
    computed = sum(sign * figures[name] for sign, name in identity.parts)
    if abs(total - computed) <= IDENTITY_TOLERANCE * abs(total):
        return CheckResult(identity.name, fiscal_year, "pass", "")
    return CheckResult(identity.name, fiscal_year, "fail", f"{identity.total} {total} vs {computed}")


def run_checks(
    *,
    values: Sequence[LineItemValue],
    annual: AnnualFacts,
    filed: Mapping[int, FiledStatements],
) -> list[CheckResult]:
    concept_values: ConceptValues = cache(annual.values)
    results: list[CheckResult] = []
    for fiscal_year in annual.fiscal_years:
        year_values = [v for v in values if v.fiscal_year == fiscal_year]
        found = [v for v in year_values if v.status in FOUND_STATUSES]
        figures = {v.line_item: v.value for v in year_values if v.value is not None}
        period_end = annual.period_end(fiscal_year)
        results.append(_coverage(found, filed.get(fiscal_year), fiscal_year, period_end))
        results.extend(_value_agreement(found, concept_values, filed, fiscal_year, period_end))
        results.extend(_identity(identity, figures, fiscal_year) for identity in IDENTITIES)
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
