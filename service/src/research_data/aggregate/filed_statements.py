from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from research_data.domain.records import (
    CalculationArc,
    FiledRow,
    InstanceFact,
    Period,
    PresentationRow,
    StatementRef,
)

ROOT_CONCEPTS = {
    "us-gaap:IncomeStatementAbstract": "income",
    "us-gaap:StatementOfFinancialPositionAbstract": "balance",
    "us-gaap:StatementOfCashFlowsAbstract": "cash_flow",
}
BALANCE_NAMES = ("BALANCE SHEET", "FINANCIAL POSITION", "FINANCIAL CONDITION")
INCOME_NAMES = ("INCOME", "OPERATIONS", "EARNINGS")


def calculation_ancestors(parents: Mapping[str, str], concept: str) -> tuple[str, ...]:
    chain: list[str] = []
    while concept in parents and parents[concept] not in chain:
        concept = parents[concept]
        chain.append(concept)
    return tuple(chain)


@dataclass(frozen=True)
class FiledStatements:
    rows: dict[str, list[FiledRow]]
    leaves: dict[str, frozenset[str]]
    has_calculation: bool
    parents: dict[str, dict[str, str]] = field(default_factory=dict)

    def concepts(self, statement: str) -> frozenset[str]:
        return frozenset(row.concept for row in self.rows.get(statement, []))

    def ancestors(self, statement: str, concept: str) -> tuple[str, ...]:
        return calculation_ancestors(self.parents.get(statement, {}), concept)

    def value(self, statement: str, concept: str, period_end: date) -> float | None:
        matches = [
            row for row in self.rows.get(statement, [])
            if row.concept == concept and row.period.end == period_end
        ]
        if not matches:
            return None
        return max(matches, key=lambda row: row.period.days or 0).value


def latest_filed_value(
    filed: Mapping[int, FiledStatements], statement: str, concept: str, fiscal_year: int, period_end: date
) -> float | None:
    for report_year in sorted((year for year in filed if year >= fiscal_year), reverse=True):
        value = filed[report_year].value(statement, concept, period_end)
        if value is not None:
            return value
    return None


def _statement_from_name(name: str) -> str | None:
    upper = name.upper()
    if "CASH FLOW" in upper:
        return "cash_flow"
    if any(word in upper for word in BALANCE_NAMES):
        return "balance"
    if any(word in upper for word in INCOME_NAMES) and "COMPREHENSIVE" not in upper:
        return "income"
    return None


def _classify(role: str, rows: Sequence[PresentationRow], names: dict[str, str]) -> tuple[str, int] | None:
    name = names.get(role)
    if "parenthetical" in role.lower() or (name and "parenthetical" in name.lower()):
        return None
    root = next((row for row in rows if row.depth == 0), None)
    if root is not None and root.concept in ROOT_CONCEPTS:
        return ROOT_CONCEPTS[root.concept], 1
    statement = _statement_from_name(name) if name else None
    return (statement, 0) if statement else None


def _roles_by_statement(
    statements: Sequence[StatementRef], presentation: Sequence[PresentationRow]
) -> dict[str, str]:
    names = {ref.role: ref.name for ref in statements}
    by_role: dict[str, list[PresentationRow]] = defaultdict(list)
    for row in presentation:
        by_role[row.role].append(row)
    chosen: dict[str, tuple[tuple[int, int], str]] = {}
    for role, rows in by_role.items():
        classified = _classify(role, rows, names)
        if classified is None:
            continue
        statement, tier = classified
        rank = (tier, len(rows))
        if statement not in chosen or rank > chosen[statement][0]:
            chosen[statement] = (rank, role)
    return {statement: role for statement, (_, role) in chosen.items()}


def _consolidated(facts: Sequence[InstanceFact], instant: bool) -> dict[str, list[InstanceFact]]:
    by_concept: dict[str, list[InstanceFact]] = defaultdict(list)
    for fact in facts:
        if not fact.dimensions and fact.period.is_instant == instant:
            by_concept[fact.concept].append(fact)
    return by_concept


def _first_by_period(facts: Sequence[InstanceFact]) -> list[InstanceFact]:
    first: dict[Period, InstanceFact] = {}
    for fact in facts:
        first.setdefault(fact.period, fact)
    return list(first.values())


def build_filed_statements(
    *,
    statements: Sequence[StatementRef],
    presentation: Sequence[PresentationRow],
    calculation: Sequence[CalculationArc],
    facts: Sequence[InstanceFact],
) -> FiledStatements:
    roles = _roles_by_statement(statements, presentation)
    rows: dict[str, list[FiledRow]] = {}
    leaves: dict[str, frozenset[str]] = {}
    parents: dict[str, dict[str, str]] = {}
    for statement, role in roles.items():
        arcs = [arc for arc in calculation if arc.role == role]
        parent_concepts = {arc.parent for arc in arcs}
        if arcs:
            parents[statement] = {arc.child: arc.parent for arc in arcs}
            leaves[statement] = frozenset({arc.child for arc in arcs} - parent_concepts)
        by_concept = _consolidated(facts, instant=statement == "balance")
        rows[statement] = [
            FiledRow(statement, row.position, row.depth, row.concept, row.label,
                     row.concept in parent_concepts, fact.period, fact.value, row.negated, fact.unit)
            for row in presentation
            if row.role == role
            for fact in _first_by_period(by_concept.get(row.concept, []))
        ]
    return FiledStatements(rows, leaves, bool(calculation), parents)
