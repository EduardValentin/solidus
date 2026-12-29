import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date

from solidus.figures.dimensional import member_sums, MemberSum, precise_facts
from solidus.figures.annual import ANNUAL_REPORT_FORM
from solidus.kernel.facade import (
    CalculationArc, FiledRow, Filing, InstanceFact, is_annual, Period, PresentationRow, REGISTRY, StatementRef,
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
class NoteRow:
    title: str
    row: FiledRow
    contradicted: bool


@dataclass(frozen=True)
class FiledStatements:
    rows: dict[str, list[FiledRow]]
    leaves: dict[str, frozenset[str]]
    has_calculation: bool
    parents: dict[str, dict[str, str]] = field(default_factory=dict)
    components: dict[tuple[str, date], MemberSum] = field(default_factory=dict)
    calculations: dict[str, list[CalculationArc]] = field(default_factory=dict)
    notes: tuple[NoteRow, ...] = ()

    def qualified_rows(self) -> dict[FiledRow, tuple[str, ...]]:
        return {r: item.label_patterns for item in REGISTRY.values() if item.qualified_label
                for r in self.rows.get(item.statement, []) if r.unit == item.unit and is_annual(r.period)
                and re.fullmatch(item.qualified_label, r.label, re.I)}

    def with_inline_labels(self, labels: Mapping[tuple[str, Period, float], str]) -> "FiledStatements":
        replacements = {}
        for row, patterns in self.qualified_rows().items():
            caption = labels.get((row.concept, row.period, row.value))
            if caption and any(re.fullmatch(pattern, caption, re.I) for pattern in patterns):
                replacements[row] = replace(row, label=caption)
        return replace(self, rows={name: [replacements.get(r, r) for r in rows] for name, rows in self.rows.items()})

    def contradicts_parent(self, row: FiledRow) -> bool:
        arcs = self.calculations.get(row.statement, ())
        parents = {arc.parent for arc in arcs if arc.child == row.concept}
        if not parents:
            return False
        amounts = defaultdict(set)
        for other in self.rows[row.statement]:
            if other.unit == row.unit and other.period == row.period:
                amounts[other.concept].add(other.value)
        for parent in parents:
            children = [arc for arc in arcs if arc.parent == parent]
            if any(len(amounts[tag]) > 1 for tag in (parent, *(arc.child for arc in children))):
                return True
            if not amounts[parent] or any(not amounts[arc.child] for arc in children):
                continue
            total = sum(arc.weight * next(iter(amounts[arc.child])) for arc in children)
            if abs(total - next(iter(amounts[parent]))) >= 0.5:
                return True
        return False

    def reconciled_children(self, statement: str, parent: str, end: date) -> dict[str, FiledRow]:
        arcs = [a for a in self.calculations.get(statement, ()) if a.parent == parent]
        if not arcs or len({a.child for a in arcs}) != len(arcs) or any(abs(a.weight) != 1 for a in arcs):
            return {}
        tags = {parent, *(a.child for a in arcs)}
        rows = [r for r in self.rows.get(statement, []) if r.period.end == end and r.concept in tags
                and (r.period.is_instant if statement == "balance" else is_annual(r.period))]
        parts = {r.concept: r for r in rows}
        if len(rows) != len(tags) or parts.keys() != tags or len({r.period for r in rows}) != 1:
            return {}
        if any(r.unit != "USD" for r in rows):
            return {}
        total = parts.pop(parent)
        return parts if sum(a.weight * parts[a.child].value for a in arcs) == total.value else {}

    def concepts(self, statement: str) -> frozenset[str]:
        return frozenset(row.concept for row in self.rows.get(statement, []))

    def ancestors(self, statement: str, concept: str) -> tuple[str, ...]:
        return calculation_ancestors(self.parents.get(statement, {}), concept)

    def amounts(self, statement: str, concept: str, period_end: date) -> set[float]:
        matches = [
            row for row in self.rows.get(statement, [])
            if row.concept == concept and row.period.end == period_end
        ]
        if not matches:
            return set()
        period = max(matches, key=lambda row: row.period.days or 0).period
        return {row.value for row in matches if row.period == period}

    def value(self, statement: str, concept: str, period_end: date) -> float | None:
        amounts = self.amounts(statement, concept, period_end)
        return amounts.pop() if len(amounts) == 1 else None


def _period_start(row: FiledRow) -> date:
    return row.period.start or row.period.end


@dataclass(frozen=True)
class AnnualReportStatement:
    accession: str
    rows: list[FiledRow]


def annual_report_statement(
    filings: Sequence[Filing], rows_by_accession: Mapping[str, Sequence[FiledRow]]
) -> AnnualReportStatement | None:
    annual_reports = {filing.accession for filing in filings if filing.form == ANNUAL_REPORT_FORM}
    longest_by_position: dict[int, tuple[str, FiledRow]] = {}
    annual_report_rows = (
        (accession, row)
        for accession in sorted(rows_by_accession) if accession in annual_reports
        for row in rows_by_accession[accession]
    )
    for accession, row in annual_report_rows:
        kept = longest_by_position.get(row.position)
        if kept is None or _period_start(row) < _period_start(kept[1]):
            longest_by_position[row.position] = (accession, row)
    if not longest_by_position:
        return None
    ordered = [longest_by_position[position] for position in sorted(longest_by_position)]
    return AnnualReportStatement(ordered[0][0], [row for _, row in ordered])


def latest_filed_amounts(
    filed: Mapping[int, FiledStatements], statement: str, concept: str, fiscal_year: int, period_end: date
) -> set[float]:
    for report_year in sorted((year for year in filed if year >= fiscal_year), reverse=True):
        amounts = filed[report_year].amounts(statement, concept, period_end)
        if amounts:
            return amounts
    return set()


def latest_filed_value(
    filed: Mapping[int, FiledStatements], statement: str, concept: str, fiscal_year: int, period_end: date
) -> float | None:
    amounts = latest_filed_amounts(filed, statement, concept, fiscal_year, period_end)
    return amounts.pop() if len(amounts) == 1 else None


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


_NOTE_LABELS = tuple(re.compile(item.note.label, re.I) for item in REGISTRY.values() if item.note)
_NOTE_TAGS = {tag for item in REGISTRY.values() if item.note for tag in item.defaults}


def _note_rows(
    notes: Sequence[StatementRef], presentation: Sequence[PresentationRow],
    calculation: Sequence[CalculationArc], facts: Sequence[InstanceFact],
) -> tuple[NoteRow, ...]:
    titles = {n.role: n.name for n in notes if n.name and "parenthetical" not in n.name.lower()}
    if not titles:
        return ()
    by_role = defaultdict(list)
    for row in presentation:
        if row.role in titles:
            by_role[row.role].append(row)
    by_concept = _consolidated(facts, instant=True)
    found = []
    for role, lines in by_role.items():
        tags = {r.concept for r in lines if r.concept in _NOTE_TAGS or
                any(pattern.fullmatch(" ".join(r.label.split())) for pattern in _NOTE_LABELS)}
        if not tags:
            continue
        arcs = [a for a in calculation if a.role == role]
        parents = {a.parent for a in arcs}
        rows = [FiledRow("note", r.position, r.depth, r.concept, r.label, r.concept in parents,
                         f.period, f.value, r.negated, f.unit)
                for r in lines for f in precise_facts(by_concept.get(r.concept, []))]
        table = FiledStatements({"note": rows}, {}, bool(arcs), calculations={"note": arcs})
        found.extend(NoteRow(titles[role], r, table.contradicts_parent(r)) for r in rows if r.concept in tags)
    return tuple(found)


def build_filed_statements(
    *,
    statements: Sequence[StatementRef],
    notes: Sequence[StatementRef] = (),
    presentation: Sequence[PresentationRow],
    calculation: Sequence[CalculationArc],
    facts: Sequence[InstanceFact],
) -> FiledStatements:
    roles = _roles_by_statement(statements, presentation)
    rows: dict[str, list[FiledRow]] = {}
    leaves: dict[str, frozenset[str]] = {}
    parents: dict[str, dict[str, str]] = {}
    components = {}
    calculations = {}
    for statement, role in roles.items():
        arcs = [arc for arc in calculation if arc.role == role]
        if statement in ("balance", "cash_flow"):
            components.update(member_sums(facts, arcs))
        parent_concepts = {arc.parent for arc in arcs}
        if arcs:
            calculations[statement] = arcs
            parents[statement] = {arc.child: arc.parent for arc in arcs}
            leaves[statement] = frozenset({arc.child for arc in arcs} - parent_concepts)
        by_concept = _consolidated(facts, instant=statement == "balance")
        rows[statement] = [
            FiledRow(statement, row.position, row.depth, row.concept, row.label,
                     row.concept in parent_concepts, fact.period, fact.value, row.negated, fact.unit)
            for row in presentation
            if row.role == role
            for fact in precise_facts(by_concept.get(row.concept, []))
        ]
    return FiledStatements(rows, leaves, bool(calculation), parents, components, calculations,
                           _note_rows(notes, presentation, calculation, facts))
