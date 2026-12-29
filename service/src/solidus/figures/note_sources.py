import re
from datetime import date

from solidus.figures.annual_values import AnnualValues
from solidus.figures.filed_statements import FiledStatements, NoteRow
from solidus.kernel.facade import FiledRow, LineItem


def _matches(item: LineItem, label: str) -> bool:
    return bool(item.note and re.fullmatch(item.note.label, " ".join(label.split()), re.I))


def matches_note(item: LineItem, row: FiledRow) -> bool:
    return bool(item.note and (row.concept in item.defaults or _matches(item, row.label)))


def note_candidates(item: LineItem, filed: FiledStatements | None, end: date) -> list[NoteRow]:
    if not filed:
        return []
    return [n for n in filed.notes if n.row.period.end == end and matches_note(item, n.row)]


def verified_note(item: LineItem, annual: AnnualValues, year: int, proposed: str | None = None) -> NoteRow | None:
    filed = annual.filed.get(year)
    if not item.note or not filed or not filed.rows.get(item.statement):
        return None
    end = annual.annual.period_end(year)
    if any(r.period.end == end and (r.concept in item.defaults or _matches(item, r.label))
           for r in filed.rows[item.statement]):
        return None
    notes = note_candidates(item, filed, end)
    notes = [n for n in notes if n.row.concept not in item.note.excluded]
    if len({(n.row.concept, n.row.value, n.row.negated, n.row.is_total, " ".join(n.row.label.lower().split()))
            for n in notes}) != 1:
        return None
    if any(n.contradicted or not n.row.period.is_instant or n.row.unit != item.unit or n.row.value < 0
           or not _matches(item, n.row.label) for n in notes):
        return None
    row = notes[0].row
    tag = row.concept
    if proposed is not None and tag != proposed:
        return None
    if tag in item.defaults:
        specific = dict(item.note.specific_labels).get(tag)
        if specific and not re.fullmatch(specific, " ".join(row.label.split()), re.I):
            return None
        if not annual.annual.confirms_instants(year, {tag: row.value}) or annual.values(tag).get(year) != row.value:
            return None
    elif (not proposed or not re.fullmatch(r"(?!us-gaap:|dei:|srt:)[a-z][a-z0-9-]*:[A-Za-z0-9]+", tag)
          or not item.example_label or not re.fullmatch(item.example_label, " ".join(row.label.split()), re.I)
          or annual.annual.carries(tag)):
        return None
    for later, report in annual.filed.items():
        if later <= year:
            continue
        if report.amounts(item.statement, tag, end) - {row.value}:
            return None
        if any(n.row.period.end == end and n.row.concept == tag and (n.contradicted or n.row.value != row.value)
               for n in report.notes):
            return None
    return notes[0]
