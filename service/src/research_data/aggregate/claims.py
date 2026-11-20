from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from research_data.aggregate.filed_statements import FiledStatements
from research_data.domain.expressions import concepts
from research_data.domain.line_items import REGISTRY, LineItem
from research_data.domain.records import LineItemValue

COVER_STATEMENT = "cover"
FOUND_STATUSES = ("resolved", "computed")
NOT_REPORTED = "not_reported"
ANNUAL = "FY"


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


def concept_off_statement(item: LineItem, statements: FiledStatements | None, concept: str) -> bool:
    if statements is None or item.statement == COVER_STATEMENT or item.statement not in statements.rows:
        return False
    return concept not in statements.concepts(item.statement)
