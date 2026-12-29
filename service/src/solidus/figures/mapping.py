import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

from solidus.figures.annual_values import AnnualValues
from solidus.figures.claims import concept_off_statement, FOUND_STATUSES, matches_filed_label, standalone_line
from solidus.figures.filed_statements import FiledStatements, latest_filed_value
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

    def from_notes(self, expression: str) -> _Outcome:
        return self.found(expression, f"from the notes, not shown on the {self.item.statement} statement")

    def mismatch(self, expression: str, concept: str) -> _Outcome:
        detail = f"{concept} is tagged outside the {self.item.statement} statement"
        return _Outcome(None, "mismatch", expression, detail)


def _from_stored(year: _Year, mapping: LineItemMapping) -> _Outcome:
    expression = mapping.expression
    missing = year.missing_concept(expression)
    if missing is not None:
        return _Outcome(None, "unmapped", expression, f"stored mapping has no value for {missing}")
    for row in year.filed_rows or ():
        if (row.concept in concepts(expression) and row.period.end == year.period_end
                and (row.period.is_instant if year.item.statement == "balance" else is_annual(row.period))
                and year.statements.contradicts_parent(row)):
            return _Outcome(None, "mismatch", expression, f"{row.concept} contradicts its filed calculation")
    off_statement = year.concept_off_statement(expression)
    if off_statement is None:
        return year.found(expression, "stored mapping")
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
    labelled = _from_label(year)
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
    return first_mismatch or _Outcome(None, "unmapped", None, "no source found")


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
            outcome = _noting_an_unchecked_year(year, _from_stored(year, mapping) if mapping else _from_defaults(year))
            if (outcome.quarterly and outcome.status in FOUND_STATUSES and outcome.expression
                    and fiscal_year == annual.fiscal_years[-1] and item.statement != COVER_STATEMENT):
                quarterly[item.name] = outcome.expression
            results.append(LineItemValue(
                item.name, "FY", fiscal_year, None, annual.period_end(fiscal_year),
                outcome.value, outcome.status, outcome.expression, outcome.detail,
            ))
    return ResolvedSources(results, quarterly)
