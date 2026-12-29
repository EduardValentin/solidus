from collections.abc import Sequence
from dataclasses import dataclass, replace

from solidus.figures.annual_values import AnnualValues
from solidus.figures.checks import identity_check
from solidus.figures.claims import has_filed_candidate
from solidus.figures.filed_statements import latest_filed_amounts
from solidus.figures.note_sources import note_candidates
from solidus.kernel.facade import CheckResult, GapEvidence, IDENTITIES, LineItemValue, REGISTRY


@dataclass(frozen=True)
class AppliedEvidence:
    values: list[LineItemValue]
    checks: list[CheckResult]
    applied: tuple[GapEvidence, ...]


def apply_gap_evidence(
    values: list[LineItemValue], annual: AnnualValues, evidence: Sequence[GapEvidence], checks: list[CheckResult],
) -> AppliedEvidence:
    if not evidence:
        return AppliedEvidence(values, checks, ())
    applied = []
    updated = {}
    accessions = annual.annual.annual_report_accessions()
    latest = accessions[max(accessions)] if accessions else None
    positions = {(v.line_item, v.fiscal_year): i for i, v in enumerate(values) if v.period_type == "FY"}
    result = list(values)
    for source in evidence:
        if source.accession != accessions.get(source.fiscal_year) or source.latest_accession != latest:
            continue
        index = positions.get((source.line_item, source.fiscal_year))
        if index is None or not _eligible(result[index], annual):
            continue
        value = result[index]
        if source.value is not None:
            affected = _affected_checks(value, source.value, result)
            if any(check.status == "fail" for check in affected):
                continue
            updated.update({(check.name, check.fiscal_year): check for check in affected})
        applied.append(source)
        result[index] = replace(value, status=source.status, value=source.value, detail=source.detail)
    return AppliedEvidence(result, [updated.get((c.name, c.fiscal_year), c) for c in checks], tuple(applied))


def _eligible(value: LineItemValue, annual: AnnualValues) -> bool:
    item = REGISTRY[value.line_item]
    report = annual.filed.get(value.fiscal_year)
    if value.status != "unmapped" or value.expression or not report or not report.rows.get(item.statement):
        return False
    if any(value.fiscal_year in annual.values(tag)
           or latest_filed_amounts(annual.filed, item.statement, tag, value.fiscal_year, value.period_end)
           for tag in item.defaults):
        return False
    return not any(has_filed_candidate(value, filing) or note_candidates(item, filing, value.period_end)
                   for year, filing in annual.filed.items() if year >= value.fiscal_year)


def _affected_checks(value: LineItemValue, amount: float, values: list[LineItemValue]) -> list[CheckResult]:
    figures = {v.line_item: v.value for v in values if v.fiscal_year == value.fiscal_year and v.value is not None}
    figures[value.line_item] = amount
    return [identity_check(identity, figures, value.fiscal_year) for identity in IDENTITIES
            if value.line_item == identity.total or any(name == value.line_item for _, name in identity.parts)]
