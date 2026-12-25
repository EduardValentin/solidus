import hashlib
from dataclasses import dataclass

from solidus.collection.ports.facade import CompanyDocumentRefused, SCALES
from solidus.figures.facade import figure_value, normalise, quote_refusal, QuotedFigure, row_position
from solidus.kernel.facade import CompanyDocument, KpiDefinition, KpiValue, written_period, WrittenPeriod
from solidus.kpis.ports.facade import KpiRefused
from solidus.kpis.usecases.kpi_ports import KpiPorts, loaded_company
from solidus.kpis.usecases.periods import written

_PERIOD_FORMS = {"FY": "FY2026 for an annual KPI", "Q": "FY2026 Q4 for a quarterly KPI"}


@dataclass(frozen=True)
class ValueRequest:
    company: str
    name: str
    period: str
    number_as_written: str
    scale: str
    document: str
    passage: str
    scale_passage: str | None


def record_kpi_value(ports: KpiPorts, request: ValueRequest) -> dict:
    ticker = loaded_company(ports.storage, request.company)
    definition = ports.store.definition(ticker, request.name)
    period = written_period(request.period)
    reasons = _request_reasons(ticker, request, definition, period)
    if reasons:
        raise KpiRefused(reasons)
    source = _document(ports, ticker, request.document)
    value = _verified_value(definition, period, source, request)
    ports.store.save_value(value)
    return {"stored": True, "period": written(value.fiscal_year, value.fiscal_quarter), "value": value.value,
            "origin": value.origin}


def _request_reasons(ticker: str, request: ValueRequest, definition: KpiDefinition | None,
                     period: WrittenPeriod | None) -> list[str]:
    reasons = []
    if definition is None:
        reasons.append(f"{ticker} has no KPI named {request.name}; define it with define_kpi first")
    elif period is None or period.period_type != definition.period_type:
        reasons.append(f"period must be written {_PERIOD_FORMS[definition.period_type]}")
    if request.scale not in SCALES:
        reasons.append(f"scale must be one of {', '.join(SCALES)}")
    return reasons


def _document(ports: KpiPorts, ticker: str, document: str) -> CompanyDocument:
    try:
        return ports.read_document(ticker, document)
    except CompanyDocumentRefused as refusal:
        raise KpiRefused([str(refusal)]) from refusal


def _verified_value(definition: KpiDefinition, period: WrittenPeriod, source: CompanyDocument,
                    request: ValueRequest) -> KpiValue:
    quote = QuotedFigure(request.number_as_written, request.scale, definition.unit, request.passage,
                         request.scale_passage)
    refusal = quote_refusal(quote, source.text)
    if refusal is not None:
        raise KpiRefused([refusal])
    keeps_words = source.kind not in (None, "web")
    row = row_position(request.passage, request.number_as_written) if keeps_words else None
    return KpiValue(
        definition.company, definition.name, period.fiscal_year, period.fiscal_quarter, figure_value(quote),
        request.number_as_written, request.scale, source.path,
        passage=request.passage if keeps_words else None,
        passage_sha256=hashlib.sha256(normalise(request.passage).encode("utf-8")).hexdigest(),
        scale_passage=request.scale_passage if keeps_words else None,
        row_label=None if row is None else row.label,
        cell_position=None if row is None else row.cell_position,
        origin="agent")
