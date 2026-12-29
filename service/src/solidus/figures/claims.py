import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from solidus.figures.filed_statements import FiledStatements
from solidus.kernel.facade import concepts, COVER_STATEMENT, FiledRow, LineItem, LineItemValue, REGISTRY

FOUND_STATUSES = ("resolved", "computed")
NOT_REPORTED = "not_reported"
ANNUAL = "FY"
REGISTRY_ORDER = list(REGISTRY)


@dataclass(frozen=True)
class Claim:
    line_item: str
    concepts: frozenset[str]
    direct: bool

    @property
    def on_balance_side(self) -> bool:
        return REGISTRY[self.line_item].balance_side is not None


def claims_of(
    values: Iterable[LineItemValue], *, fiscal_year: int, statement: str, concept: str,
    ancestors: Sequence[str] = (),
) -> list[Claim]:
    claims = []
    for value in values:
        if (value.period_type != ANNUAL or value.fiscal_year != fiscal_year or value.status not in FOUND_STATUSES
                or not value.expression or REGISTRY[value.line_item].statement != statement):
            continue
        claimed = frozenset(concepts(value.expression))
        claim = Claim(value.line_item, claimed, concept in claimed)
        if claim.direct or (claim.on_balance_side and claimed & set(ancestors)):
            claims.append(claim)
    return sorted(claims, key=lambda claim: claim.line_item)


def _preference(claim: Claim) -> tuple:
    return len(claim.concepts) > 1, REGISTRY_ORDER.index(claim.line_item)


def assigned_line_item(
    values: Iterable[LineItemValue], *, fiscal_year: int, statement: str, concept: str,
    ancestors: Sequence[str] = (),
) -> str | None:
    claims = claims_of(values, fiscal_year=fiscal_year, statement=statement, concept=concept, ancestors=ancestors)
    candidates = [claim for claim in claims if claim.direct] or [claim for claim in claims if claim.on_balance_side]
    if not candidates:
        return None
    return min(candidates, key=_preference).line_item


def concept_off_statement(item: LineItem, statements: FiledStatements | None, concept: str) -> bool:
    if statements is None or item.statement == COVER_STATEMENT or item.statement not in statements.rows:
        return False
    return concept not in statements.concepts(item.statement)


def matches_filed_label(item: LineItem, row: FiledRow) -> bool:
    return any(re.fullmatch(pattern, row.label, re.I) for pattern in item.label_patterns) or any(
        row.concept == tag and re.fullmatch(pattern, row.label, re.I) for tag, pattern in item.filed_alternatives)


def has_filed_candidate(value: LineItemValue, statements: FiledStatements) -> bool:
    item = REGISTRY[value.line_item]
    return any(row.period.end == value.period_end and (
        matches_filed_label(item, row) or
        item.qualified_label and re.fullmatch(item.qualified_label, row.label, re.I) or
        item.example_label and re.fullmatch(item.example_label, " ".join(row.label.split()), re.I))
        for row in statements.rows.get(item.statement, []))


def standalone_line(item: LineItem, statements: FiledStatements, row: FiledRow) -> bool:
    return standalone_context(item, statements, row) and not statements.contradicts_parent(row)


def standalone_context(item: LineItem, statements: FiledStatements, row: FiledRow) -> bool:
    ancestors = statements.ancestors(item.statement, row.concept)
    if item.required_parent and item.required_parent not in ancestors:
        return False
    if item.name == "long_term_debt" and "us-gaap:LiabilitiesCurrent" in ancestors:
        return False
    return not item.competing_label or not any(
        other.concept != row.concept and other.period == row.period and other.value
        and (not item.required_parent or item.required_parent in statements.ancestors(item.statement, other.concept)
             or not statements.ancestors(item.statement, other.concept))
        and re.search(item.competing_label, other.label, re.IGNORECASE)
        for other in statements.rows[item.statement]
    )
