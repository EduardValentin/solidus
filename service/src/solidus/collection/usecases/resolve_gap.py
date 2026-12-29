import hashlib
from functools import partial
from math import isfinite

from solidus.collection.ports.facade import CompanyDocumentRefused, DatabaseBusy, SCALES
from solidus.collection.usecases.company_documents import company_document
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.corrections import Corrections
from solidus.collection.usecases.derivation import (
    CollectionFailed, derive_company, DerivedCompany, with_evidence, write_derived, WriteRefused,
)
from solidus.collection.usecases.gap_documents import FULL_REPORT, report_path
from solidus.figures.facade import figure_value, normalise, quote_refusal, QuotedFigure
from solidus.kernel.facade import GapEvidence, InvalidTicker, REGISTRY, ticker_symbol

OUTCOMES = ("reported", "confirmed_zero", "not_separately_disclosed")


def _refused(reason: str) -> dict:
    return {"accepted": False, "reason": reason, "value": None}


def _refusals(source: GapEvidence, derived: DerivedCompany) -> list[str]:
    key = source.line_item, source.fiscal_year
    if any((e.line_item, e.fiscal_year) == key and e.latest_accession == source.latest_accession
           and e.accession == source.accession for e in derived.saved.evidence):
        return ["this gap already has a cited resolution"]
    if not any((v.line_item, v.fiscal_year) == key and v.period_type == "FY" and v.detail == source.detail
               for v in derived.values):
        return ["only an open gap with a filed statement and no conflicting source or failed identity can be closed"]
    return []


def resolve_gap(
    context: ServiceContext, *, ticker: str, line_item: str, fiscal_year: int, outcome: str, document: str,
    passage: str, number_as_written: str | None = None, scale: str | None = None, scale_passage: str | None = None,
) -> dict:
    item = REGISTRY.get(line_item)
    if not item or item.unit != "USD" or not item.defaults:
        return _refused("choose a named annual USD line item")
    if outcome not in OUTCOMES:
        return _refused(f"choose one of {', '.join(OUTCOMES)}")
    if not 20 <= len(normalise(passage)) <= 1500 or (scale_passage and len(scale_passage) > 500):
        return _refused("quote 20 to 1500 characters and at most 500 for the scale heading")
    try:
        ticker = ticker_symbol(ticker)
        source = company_document(context, ticker, document)
        if source.kind != FULL_REPORT or normalise(passage) not in normalise(source.text):
            return _refused("quote the exact passage from a saved annual_report_full")
        if outcome == "reported":
            if not number_as_written or scale not in SCALES:
                return _refused("supply the number as written and its scale")
            quote = QuotedFigure(number_as_written, scale, item.unit, passage, scale_passage)
            if reason := quote_refusal(quote, source.text):
                return _refused(reason)
            amount = figure_value(quote)
            if not isfinite(amount):
                return _refused("the amount is outside the supported range")
        else:
            if any(field is not None for field in (number_as_written, scale, scale_passage)):
                return _refused("only a reported amount takes a number or scale")
            amount = 0.0 if outcome == "confirmed_zero" else None

        derived = derive_company(context, ticker=ticker)
        reports = derived.annual.annual_report_accessions()
        accession = reports.get(fiscal_year)
        if (not accession or source.path != report_path(ticker, accession)
                or not any(f.accession == accession and f.period_end == derived.annual.period_end(fiscal_year)
                           for f in derived.filings)):
            return _refused("cite this company's annual filing for the requested fiscal year")
        evidence = GapEvidence(line_item, fiscal_year, outcome, amount, accession, reports[max(reports)],
                               source.path, hashlib.sha256(source.text.encode()).hexdigest(),
                               normalise(passage), normalise(scale_passage) if scale_passage else None,
                               number_as_written, scale)
        save = Corrections(evidence=(evidence,))
        trial = with_evidence(derived, save)
        refusal = partial(_refusals, evidence)
        if reasons := refusal(trial):
            return _refused(reasons[0])
        write_derived(context, trial, save=save, refusal=refusal)
    except (InvalidTicker, CompanyDocumentRefused, CollectionFailed, DatabaseBusy, WriteRefused) as error:
        return _refused(str(error))
    return {"accepted": True, "reason": None, "value": amount}
