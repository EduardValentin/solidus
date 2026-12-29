import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import date

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import concept_off_statement, FOUND_STATUSES, matches_filed_label, standalone_context, standalone_line
from solidus.figures.filed_statements import FiledStatements, latest_filed_value
from solidus.figures.note_sources import verified_note
from solidus.kernel.facade import (
    concepts,
    COVER_STATEMENT,
    evaluate,
    FiledRow,
    LineItem,
    LineItemMapping,
    LineItemValue,
    REGISTRY,
    is_annual,
)


@dataclass(frozen=True)
class _Outcome:
    value: float | None
    status: str
    expression: str | None
    detail: str
    quarterly: bool = True


@dataclass(frozen=True)
class _Year:
    fiscal_year: int
    item: LineItem
    statements: FiledStatements | None
    annual_values: AnnualValues

    @property
    def filed_rows(self) -> list[FiledRow] | None:
        if self.statements is None or self.item.statement == COVER_STATEMENT:
            return None
        return self.statements.rows.get(self.item.statement)

    @property
    def period_end(self) -> date:
        return self.annual_values.annual.period_end(self.fiscal_year)

    def later_report(self) -> FiledStatements | None:
        """The newest later annual report whose statement still shows this year."""
        for report_year in sorted(self.annual_values.filed, reverse=True):
            statements = self.annual_values.filed[report_year]
            if report_year > self.fiscal_year and any(
                row.period.end == self.period_end for row in statements.rows.get(self.item.statement, [])
            ):
                return statements
        return None

    def shown_later(self, expression: str) -> bool:
        return all(
            latest_filed_value(self.annual_values.filed, self.item.statement, c, self.fiscal_year + 1, self.period_end)
            == self.annual_values.values(c)[self.fiscal_year]
            for c in concepts(expression)
        )

    def is_sub_total(self, amount: float) -> bool:
        return self.item.totalled_by is not None and any(
            row.period.end == self.period_end and row.value > amount
            and re.search(self.item.totalled_by, row.label, re.IGNORECASE)
            for row in self.filed_rows
        )

    def missing_concept(self, expression: str) -> str | None:
        return next((c for c in concepts(expression) if self.fiscal_year not in self.annual_values.values(c)), None)

    def concept_off_statement(self, expression: str) -> str | None:
        return next((c for c in concepts(expression) if concept_off_statement(self.item, self.statements, c)), None)

    def found(self, expression: str, detail: str) -> _Outcome:
        figures = {c: self.annual_values.values(c)[self.fiscal_year] for c in concepts(expression)}
        status = "resolved" if len(figures) == 1 else "computed"
        outside_company_facts = [
            f"{c} is not in the SEC's company facts; its amount comes from the filed statement"
            for c in figures if self.annual_values.from_filed_statement(c)
        ]
        full_detail = "; ".join(part for part in (detail, *outside_company_facts) if part)
        return _Outcome(evaluate(expression, figures), status, expression, full_detail)

    def verified_note(self, proposed: str | None = None) -> _Outcome | None:
        note = verified_note(self.item, self.annual_values, self.fiscal_year, proposed)
        if not note:
            return None
        detail = f'filed note "{note.title}", row "{note.row.label}"'
        return _Outcome(note.row.value, "resolved", note.row.concept, detail, quarterly=False)

    def from_notes(self, expression: str) -> _Outcome:
        return self.found(expression, f"from the notes, not shown on the {self.item.statement} statement")

    def mismatch(self, expression: str, concept: str) -> _Outcome:
        detail = f"{concept} is tagged outside the {self.item.statement} statement"
        return _Outcome(None, "mismatch", expression, detail)


def _confirmed_later(year: _Year, row: FiledRow) -> bool:
    report = year.later_report()
    item = year.item
    if not report or not item.required_parent:
        return False
    parts = report.reconciled_children(item.statement, item.required_parent, year.period_end)
    confirmed = parts.get(row.concept)
    return bool(confirmed and confirmed.value == row.value and confirmed.label == row.label
                and standalone_line(item, report, confirmed))


def _source_rows(year: _Year, tags: set[str]) -> Iterator[tuple[FiledStatements, FiledRow]]:
    remaining = set(tags)
    for fiscal_year, report in sorted(year.annual_values.filed.items(), reverse=True):
        if fiscal_year < year.fiscal_year:
            break
        needed = tags if fiscal_year == year.fiscal_year else remaining
        rows = [r for r in report.rows.get(year.item.statement, ())
                if r.period.end == year.period_end and r.concept in needed
                and (r.period.is_instant if year.item.statement == "balance" else is_annual(r.period))]
        for row in rows:
            yield report, row
            remaining.discard(row.concept)


def _source_problem(year: _Year, expression: str) -> _Outcome | None:
    tags = set(concepts(expression))
    item = year.item
    for report, row in _source_rows(year, tags):
        if report.contradicts_parent(row) and not _confirmed_later(year, row):
            return _Outcome(None, "mismatch", expression, f"{row.concept} contradicts its filed calculation")
        if item.qualified_label and re.fullmatch(item.qualified_label, row.label, re.I):
            return _Outcome(None, "mismatch", expression, "the filing does not confirm a complete line")
        if len(tags) != 1:
            continue
        if (row.concept in dict(item.additive_parts) or matches_filed_label(item, row) or item.qualified_label):
            if not standalone_context(item, report, row):
                return _Outcome(None, "mismatch", expression, "the proposed row is not a standalone line")
    return None


def _filed_source(year: _Year, mapping: LineItemMapping) -> tuple | None:
    if not year.statements:
        return None
    if mapping.from_note:
        note = verified_note(year.item, year.annual_values, year.fiscal_year, mapping.expression)
        if not note:
            return None
        rows = [note.row]
    else:
        rows = year.filed_rows or []
    source = []
    for tag in concepts(mapping.expression):
        matched = [r for r in rows if r.concept == tag and r.period.end == year.period_end
                   and (r.period.is_instant if year.item.statement == "balance" else is_annual(r.period))]
        if len(matched) != 1:
            return None
        row = matched[0]
        if not row.label.strip() or row.unit != year.item.unit:
            return None
        if not mapping.from_note and year.annual_values.values(tag).get(year.fiscal_year) != row.value:
            return None
        source.append((tag, " ".join(row.label.casefold().split()), row.unit, row.negated, row.is_total))
    return tuple(source)


def _same_filed_source(year: _Year, mapping: LineItemMapping) -> bool:
    prior = year.annual_values.annual.year_before(year.fiscal_year)
    if prior is None:
        return False
    before = _Year(prior, year.item, year.annual_values.filed.get(prior), year.annual_values)
    source = _filed_source(before, mapping)
    return bool(source and source == _filed_source(year, mapping))


def _from_stored(year: _Year, mapping: LineItemMapping) -> _Outcome:
    expression = mapping.expression
    if mapping.from_company_rule and not _same_filed_source(year, mapping):
        return _Outcome(None, "mismatch", expression, "the prior company source is no longer verified")
    if mapping.origin == "proposal" or mapping.from_note:
        if note := year.verified_note(expression):
            return note
        if mapping.from_note:
            return _Outcome(None, "mismatch", expression, "the approved note source is no longer verified")
    missing = year.missing_concept(expression)
    if missing is not None:
        return _Outcome(None, "unmapped", expression, f"stored mapping has no value for {missing}")
    off_statement = year.concept_off_statement(expression)
    if off_statement is None:
        match = any(row.concept == expression and row.period.end == year.period_end and
                    matches_filed_label(year.item, row) for row in year.filed_rows or ())
        return replace(year.found(expression, "stored mapping"), quarterly=not (match and year.item.needs_filed_context))
    if year.item.notes_allowed:
        return year.from_notes(expression)
    return year.mismatch(expression, off_statement)


def _from_label(year: _Year) -> _Outcome | None:
    rows = year.filed_rows
    if rows is None or not (year.item.label_patterns or year.item.filed_alternatives):
        return None
    matches = {
        row.concept: row.label
        for row in rows
        if row.period.end == year.period_end
        and (row.unit == year.item.unit or row.unit is None and not year.item.needs_filed_context)
        and (row.period.is_instant if year.item.statement == "balance" else is_annual(row.period))
        and re.fullmatch(r"[a-z][a-z0-9-]*:[A-Za-z0-9]+", row.concept)
        and matches_filed_label(year.item, row)
        and standalone_line(year.item, year.statements, row)
        and year.statements.value(year.item.statement, row.concept, year.period_end) is not None
    }
    if len(matches) != 1:
        return None
    [(concept, label)] = matches.items()
    later = year.later_report()
    shown = (later or year.statements).value(year.item.statement, concept, year.period_end)
    own = year.statements.value(year.item.statement, concept, year.period_end)
    if (later is not None and shown is None) or (own is not None and year.is_sub_total(own)):
        return None
    same_amount = next((expression for expression in year.item.defaults
                        if year.missing_concept(expression) is None and year.found(expression, "").value == shown), None)
    if same_amount is not None and not year.item.needs_filed_context:
        return year.found(same_amount, f'the filed row "{label}" shows this amount')
    if year.missing_concept(concept) is not None:
        return None
    return replace(year.found(concept, f'matched the filed row "{label}"'), quarterly=not year.item.needs_filed_context)


def _from_parts(year: _Year) -> _Outcome | None:
    item = year.item
    if not item.additive_parts or not year.statements:
        return None
    rows = year.statements.reconciled_children(item.statement, item.required_parent, year.period_end)
    parts = dict(item.additive_parts)
    for tag, label in parts.items():
        row = rows.get(tag)
        if not row or row.value < 0 or not re.fullmatch(label, row.label, re.I):
            return None
        if year.annual_values.values(tag).get(year.fiscal_year) != row.value:
            return None
    arcs = year.statements.calculations.get(item.statement, ())
    if any(a.parent == item.required_parent and a.child in parts and a.weight != 1 for a in arcs):
        return None
    if item.competing_label and any(
        tag not in parts and row.value and re.search(item.competing_label, row.label, re.I)
        for tag, row in rows.items()
    ):
        return None
    expression = " + ".join(parts)
    return replace(year.found(expression, f"separate lines reconciled to {item.required_parent}"), quarterly=False)


def _from_defaults(year: _Year) -> _Outcome:
    first_mismatch: _Outcome | None = None
    restated: str | None = None
    for expression in year.item.defaults:
        if year.missing_concept(expression) is not None:
            continue
        off_statement = year.concept_off_statement(expression)
        if off_statement is None:
            return year.found(expression, "")
        first_mismatch = first_mismatch or year.mismatch(expression, off_statement)
        if restated is None and year.shown_later(expression):
            restated = expression
    if restated is not None:
        return year.found(restated, "shown under this tag by a later annual report")
    if first_mismatch is not None and year.item.notes_allowed and year.item.filed_alternatives:
        return year.from_notes(first_mismatch.expression)
    labelled = _from_parts(year) or _from_label(year)
    if labelled is not None:
        return labelled
    if year.statements:
        for concept in year.item.defaults:
            subtotal = year.statements.components.get((concept, year.period_end))
            if subtotal is None:
                continue
            reported = year.annual_values.values(concept).get(year.fiscal_year)
            if reported is not None and reported != subtotal.value:
                return _Outcome(None, "mismatch", concept, f"{concept} disagrees with the filed member sum")
            detail = f"sum of {', '.join(subtotal.members)}, reconciled to {subtotal.parent}"
            return _Outcome(subtotal.value, "computed", concept, detail, quarterly=False)
    if first_mismatch is not None and year.item.notes_allowed:
        return year.from_notes(first_mismatch.expression)
    return year.verified_note() or first_mismatch or _Outcome(None, "unmapped", None, "no source found")


def _noting_an_unchecked_year(year: _Year, outcome: _Outcome) -> _Outcome:
    if year.item.statement == COVER_STATEMENT or year.filed_rows is not None or outcome.status not in FOUND_STATUSES:
        return outcome
    note = f"not checked: no filed {year.item.statement} statement for this year"
    return replace(outcome, detail=f"{outcome.detail}; {note}" if outcome.detail else note)


def _covering(mappings: Sequence[LineItemMapping], fiscal_year: int) -> LineItemMapping | None:
    covering = [
        m for m in mappings
        if (m.fiscal_year_from is None or m.fiscal_year_from <= fiscal_year)
        and (m.fiscal_year_to is None or fiscal_year <= m.fiscal_year_to)
    ]
    return covering[-1] if covering else None


@dataclass(frozen=True)
class ResolvedSources:
    values: list[LineItemValue]
    quarterly: dict[str, str]


def resolve(*, annual_values: AnnualValues, stored: Sequence[LineItemMapping]) -> list[LineItemValue]:
    return resolve_sources(annual_values=annual_values, stored=stored).values


def resolve_sources(*, annual_values: AnnualValues, stored: Sequence[LineItemMapping]) -> ResolvedSources:
    annual = annual_values.annual
    results: list[LineItemValue] = []
    quarterly = {}
    for item in REGISTRY.values():
        mappings = [m for m in stored if m.line_item == item.name]
        if not (item.defaults or item.label_patterns or item.filed_alternatives or item.example_label or mappings):
            continue
        for fiscal_year in annual.fiscal_years:
            year = _Year(fiscal_year, item, annual_values.filed.get(fiscal_year), annual_values)
            mapping = _covering(mappings, fiscal_year)
            outcome = _from_stored(year, mapping) if mapping else _from_defaults(year)
            if (outcome.status in FOUND_STATUSES and outcome.expression and
                    (mapping or item.qualified_label or outcome.expression in dict(item.additive_parts))):
                outcome = _source_problem(year, outcome.expression) or outcome
            outcome = _noting_an_unchecked_year(year, outcome)
            if (outcome.quarterly and outcome.status in FOUND_STATUSES and outcome.expression
                    and fiscal_year == annual.fiscal_years[-1] and item.statement != COVER_STATEMENT):
                quarterly[item.name] = outcome.expression
            results.append(LineItemValue(
                item.name, "FY", fiscal_year, None, annual.period_end(fiscal_year),
                outcome.value, outcome.status, outcome.expression, outcome.detail,
            ))
    return ResolvedSources(results, quarterly)
