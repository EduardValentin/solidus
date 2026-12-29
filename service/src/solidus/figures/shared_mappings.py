import re
from collections import defaultdict
from collections.abc import Collection
from dataclasses import replace

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import standalone_line
from solidus.figures.checks import BalanceYear, conflicting_claims, ProposedSource, run_checks
from solidus.kernel.facade import (
    concepts, IDENTITIES, is_annual, LineItemValue, MappingExample, REGISTRY,
)


def _key(concept: str, label: str, unit: str, negated: bool, total: bool) -> tuple:
    prefix, _, local = concept.partition(":")
    taxonomy = prefix if prefix in ("us-gaap", "dei", "srt") else "extension"
    return taxonomy, local, " ".join(label.lower().split()), unit, negated, total


def _candidates(value: LineItemValue, annual: AnnualValues, examples: dict) -> set[str]:
    item = REGISTRY[value.line_item]
    statement = annual.filed.get(value.fiscal_year)
    pattern = item.example_label
    if not pattern or not statement:
        return set()
    candidates = set()
    possible = set()
    for row in statement.rows.get(item.statement, []):
        key = _key(row.concept, row.label, row.unit, row.negated, row.is_total)
        if not re.fullmatch(pattern, key[2]):
            continue
        if row.unit != item.unit or row.period.end != value.period_end:
            continue
        if not (row.period.is_instant if item.statement == "balance" else is_annual(row.period)):
            continue
        possible.add((row.concept, row.value, row.period))
        if examples.get(key) != {value.line_item}:
            continue
        if not re.fullmatch(r"[a-z][a-z0-9-]*:[A-Za-z0-9]+", row.concept):
            continue
        if not standalone_line(item, statement, row):
            continue
        if annual.values(row.concept).get(value.fiscal_year) == row.value:
            candidates.add(row.concept)
    return candidates if len(possible) == 1 else set()


def apply_examples(values: list[LineItemValue], annual: AnnualValues,
                   examples: Collection[MappingExample]) -> list[LineItemValue]:
    if not examples:
        return values
    by_row = defaultdict(set)
    for e in examples:
        by_row[_key(e.concept, e.label, e.unit, e.negated, e.is_total)].add(e.line_item)
    result = list(values)
    for index, value in enumerate(values):
        if value.status != "unmapped" or value.expression is not None:
            continue
        matches = _candidates(value, annual, by_row)
        if len(matches) != 1:
            continue
        concept = matches.pop()
        year = value.fiscal_year
        if any(v.fiscal_year == year and v.expression and concept in concepts(v.expression) for v in result):
            continue
        candidate = replace(value, expression=concept, status="resolved", value=annual.values(concept)[year],
                            detail="matched a previously validated mapping by filed tag, label and unit")
        trial = [candidate if v is value else v for v in result]
        balance = BalanceYear(year, annual.filed[year], value.period_end)
        if conflicting_claims(ProposedSource(value.line_item, [concept]), [balance], trial):
            continue
        checks = {i.name for i in IDENTITIES if i.total == value.line_item or
                  any(name == value.line_item for _, name in i.parts)}
        checks.add(f"value_agreement:{value.line_item}")
        if not any(c.fiscal_year == year and c.name in checks and c.status == "fail"
                   for c in run_checks(values=trial, annual_values=annual)):
            result[index] = candidate
    return result
