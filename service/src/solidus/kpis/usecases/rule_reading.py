import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from solidus.collection.ports.facade import CompanyDocumentRefused
from solidus.figures.facade import (
    DOCUMENT_PLACEHOLDER,
    figure_value,
    normalise,
    quote_refusal,
    QuotedFigure,
    row_reading,
)
from solidus.kernel.facade import KpiDefinition, KpiValue, period_name, StoredDocument, WrittenPeriod
from solidus.kpis.usecases.kpi_ports import KpiPorts, loaded_company, reading
from solidus.kpis.usecases.periods import period_ends, waiting

MOST_DAYS_TO_A_PRESS_RELEASE = 100


@dataclass(frozen=True)
class RuleOutcome:
    name: str
    period: str
    value: float | None
    document: str | None
    reason: str | None


def read_by_rule(ports: KpiPorts, company: str) -> list[RuleOutcome]:
    ticker = loaded_company(ports.storage, company)
    with reading(ports.storage) as reader:
        unread = waiting(ports.store, reader, ticker)
        ends = period_ends(reader, ticker)
        saved = reader.documents(ticker)
    values = ports.store.values(ticker)
    return [_outcome(ports, definition, period, last_value_before(values, definition, period), ends.get(period), saved)
            for definition, period in unread]


def last_value_before(values: Sequence[KpiValue], definition: KpiDefinition, period: WrittenPeriod) -> KpiValue | None:
    wanted = (period.fiscal_year, period.fiscal_quarter or 0)
    earlier = (value for value in values
               if value.name == definition.name and (value.fiscal_year, value.fiscal_quarter or 0) < wanted)
    return max(earlier, key=lambda each: (each.fiscal_year, each.fiscal_quarter or 0), default=None)


def _outcome(ports: KpiPorts, definition: KpiDefinition, period: WrittenPeriod, last: KpiValue | None,
             end: date | None, saved: Sequence[StoredDocument]) -> RuleOutcome:
    written = period_name(period.fiscal_year, period.fiscal_quarter)
    value = _value_by_rule(ports, definition, period, last, end, saved)
    if isinstance(value, str):
        return RuleOutcome(definition.name, written, None, None, value)
    ports.store.save_value(value)
    return RuleOutcome(definition.name, written, value.value, value.document, None)


def _value_by_rule(ports: KpiPorts, definition: KpiDefinition, period: WrittenPeriod, last: KpiValue | None,
                   end: date | None, saved: Sequence[StoredDocument]) -> KpiValue | str:
    """A string is the reason the KPI is left."""
    kind = definition.where_reported
    written = period_name(period.fiscal_year, period.fiscal_quarter)
    if kind == "web":
        return "web documents are not tied to a period"
    if last is None or last.row_label is None or last.cell_position is None:
        return "no earlier value was read from a table row"
    if end is None:
        return f"the period end of {written} is not known"
    path = _document_of_the_period(kind, end, saved)
    if path is None:
        return f"no {kind} document is saved for {written}"
    try:
        document = ports.read_document(definition.company, path)
    except CompanyDocumentRefused as refusal:
        return str(refusal)
    row = row_reading(document.text, last.row_label, last.cell_position, definition.unit)
    if isinstance(row, str):
        return row.replace(DOCUMENT_PLACEHOLDER, document.path)
    kept = last.scale_passage is not None and normalise(last.scale_passage) in normalise(document.text)
    scale_passage = last.scale_passage if kept else None
    quote = QuotedFigure(row.number_as_written, last.scale, definition.unit, row.passage, scale_passage)
    if refusal := quote_refusal(quote, document.text):
        return refusal
    return replace(
        last, fiscal_year=period.fiscal_year, fiscal_quarter=period.fiscal_quarter, value=figure_value(quote),
        number_as_written=row.number_as_written, document=document.path, passage=row.passage,
        passage_sha256=hashlib.sha256(normalise(row.passage).encode("utf-8")).hexdigest(),
        scale_passage=scale_passage, origin="rule")


def _document_of_the_period(kind: str, end: date, saved: Sequence[StoredDocument]) -> str | None:
    of_kind = [document for document in saved if document.kind == kind and document.period_end is not None]
    if kind == "press_release":
        latest = end + timedelta(days=MOST_DAYS_TO_A_PRESS_RELEASE)
        releases = (document for document in of_kind if end < document.period_end <= latest)
        found = min(releases, key=lambda each: each.period_end, default=None)
    else:
        found = next((document for document in of_kind if document.period_end == end), None)
    return None if found is None else found.path
