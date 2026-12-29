import re
from collections import defaultdict
from collections.abc import Collection
from dataclasses import replace

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import standalone_line
from solidus.figures.note_sources import note_candidates, verified_note
from solidus.figures.checks import BalanceYear, conflicting_claims, ProposedSource, run_checks
from solidus.kernel.facade import (
    concepts, FiledRow, IDENTITIES, is_annual, LineItemValue, MappingExample, REGISTRY,
)


def _key(row: FiledRow | MappingExample) -> tuple:
    prefix, _, local = row.concept.partition(":")
    taxonomy = prefix if prefix in ("us-gaap", "dei", "srt") else "extension"
    note = row.from_note if isinstance(row, MappingExample) else row.statement == "note"
    return taxonomy, local, " ".join(row.label.lower().split()), row.unit, row.negated, row.is_total, note


def _candidates(value: LineItemValue, annual: AnnualValues, examples: dict) -> set[str]:
    item = REGISTRY[value.line_item]
    statement = annual.filed.get(value.fiscal_year)
    pattern = item.example_label
    if not pattern or not statement:
        return set()
    candidates = set()
    possible = set()
    for row in statement.rows.get(item.statement, []):
        if not re.fullmatch(pattern, " ".join(row.label.lower().split())):
            continue
        if row.unit != item.unit or row.period.end != value.period_end:
            continue
        if not (row.period.is_instant if item.statement == "balance" else is_annual(row.period)):
            continue
        possible.add((row.concept, row.value, row.period))
        if examples.get(_key(row)) != {value.line_item}:
            continue
        if not re.fullmatch(r"[a-z][a-z0-9-]*:[A-Za-z0-9]+", row.concept):
            continue
        if not standalone_line(item, statement, row):
            continue
        if annual.values(row.concept).get(value.fiscal_year) == row.value:
            candidates.add(row.concept)
    return candidates if len(possible) == 1 else set()


def _example_match(value: LineItemValue, annual: AnnualValues, examples: dict) -> LineItemValue | None:
    report = annual.filed.get(value.fiscal_year)
    item = REGISTRY[value.line_item]
    if report:
        for note in note_candidates(item, report, value.period_end):
            if examples.get(_key(note.row)) != {value.line_item}:
                continue
            if verified_note(item, annual, value.fiscal_year, note.row.concept):
                return replace(value, expression=note.row.concept, status="resolved", value=note.row.value,
                               detail=f'matched a previously validated mapping in filed note "{note.title}"')
    matches = _candidates(value, annual, examples)
    if len(matches) != 1:
        return None
    concept = matches.pop()
    return replace(value, expression=concept, status="resolved", value=annual.values(concept)[value.fiscal_year],
                   detail="matched a previously validated mapping by filed tag, label and unit")


def apply_examples(values: list[LineItemValue], annual: AnnualValues,
                   examples: Collection[MappingExample]) -> list[LineItemValue]:
    if not examples:
        return values
    by_row = defaultdict(set)
    for e in examples:
        by_row[_key(e)].add(e.line_item)
    result = list(values)
    for index, value in enumerate(values):
        if value.status != "unmapped" or value.expression is not None:
            continue
        candidate = _example_match(value, annual, by_row)
        if candidate is None:
            continue
        concept = candidate.expression
        year = value.fiscal_year
        if any(v.fiscal_year == year and v.expression and concept in concepts(v.expression) for v in result):
            continue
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
