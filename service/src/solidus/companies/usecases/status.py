from dataclasses import dataclass

from solidus.companies.ports.facade import CompanySigns
from solidus.companies.usecases.answers import job_answer, moment
from solidus.companies.usecases.collection_requests import is_stale
from solidus.companies.usecases.company_ports import CompanyPorts, known_company, reading
from solidus.companies.usecases.gaps import active_evidence, company_gaps
from solidus.companies.usecases.revenue import recent_revenue
from solidus.kernel.facade import InvalidTicker, KnownCompany, ticker_symbol

DEPTHS = ("loaded", "researched", "projected")
BANK_CODES = range(6000, 6200)
INSURER_CODES = range(6300, 6412)
BANK_WARNING = "a bank's statements do not fit the standard rows"
INSURER_WARNING = "an insurer's statements do not fit the standard rows"
NOT_LOADED_SENTENCE = "not loaded; ask for the load again"
STALE_SENTENCE = "data is more than seven days old"
NOT_LOADED = CompanySigns(None, ())


@dataclass(frozen=True)
class _Figures:
    gaps: dict | None
    revenue: dict | None
    year_end_changes: list[str]


def list_entry(ports: CompanyPorts, known: KnownCompany) -> dict:
    return _entry(ports, known, _signs(ports, known), _figures(ports, known))


def company_status(ports: CompanyPorts, known: KnownCompany) -> dict:
    signs, figures = _signs(ports, known), _figures(ports, known, include_evidence=True)
    gaps = None if figures.gaps is None else {key: figures.gaps[key] for key in ("groups", "evidence")}
    return {**_entry(ports, known, signs, figures), "gaps": gaps, "waiting": list(signs.waiting),
            "year_end_changes": figures.year_end_changes,
            "proposal_refusal": proposal_refusal(known.company.ticker, signs.depth)}


def company_depth(ports: CompanyPorts, ticker: str) -> str | None:
    """None for a company that is not loaded, also for a ticker that names none. Queues nothing."""
    try:
        known = known_company(ports, ticker_symbol(ticker))
    except InvalidTicker:
        return None
    return None if known is None else _signs(ports, known).depth


def proposal_refusal(company: str, depth: str | None) -> str | None:
    """Why no projection can be proposed, so it is known before a run is started."""
    if depth in ("researched", "projected"):
        return None
    return f"{company} is not researched; run research first"


def industry_warning(sic: str | None) -> str | None:
    if sic is None or not sic.isdecimal():
        return None
    code = int(sic)
    if code in BANK_CODES:
        return BANK_WARNING
    if code in INSURER_CODES:
        return INSURER_WARNING
    return None


def _entry(ports: CompanyPorts, known: KnownCompany, signs: CompanySigns, figures: _Figures) -> dict:
    company = known.company
    jobs = ports.jobs.waiting(company.ticker)
    return {
        "ticker": company.ticker,
        "name": company.name,
        "favourite": known.favourite,
        "depth": signs.depth,
        "loaded_at": moment(known.loaded_at),
        "refreshed_at": moment(known.refreshed_at),
        "warning": industry_warning(company.sic),
        "jobs": [job_answer(job) for job in jobs],
        "attention": _attention(ports, known, signs, figures, bool(jobs)),
        "revenue": figures.revenue,
    }


def _attention(ports: CompanyPorts, known: KnownCompany, signs: CompanySigns, figures: _Figures,
               has_waiting_job: bool) -> list[str]:
    # A missing breakdown alone asks nothing of the owner; beside a line item gap it is counted as the page lists it
    sentences = ([group["sentence"] for group in figures.gaps["groups"]]
                 if figures.gaps is not None and figures.gaps["line_items"] else [])
    if known.loaded_at is None and not has_waiting_job:
        sentences.append(NOT_LOADED_SENTENCE)
    if is_stale(known, ports.now()):
        sentences.append(STALE_SENTENCE)
    return [*sentences, *signs.waiting]


def _signs(ports: CompanyPorts, known: KnownCompany) -> CompanySigns:
    if known.loaded_at is None:
        return NOT_LOADED
    reported = [source.signs(known.company.ticker) for source in ports.signs]
    depths = ["loaded", *(signs.depth for signs in reported if signs.depth is not None)]
    waiting = tuple(text for signs in reported for text in signs.waiting)
    return CompanySigns(max(depths, key=DEPTHS.index), waiting)


def _figures(ports: CompanyPorts, known: KnownCompany, *, include_evidence: bool = False) -> _Figures:
    ticker = known.company.ticker
    with reading(ports) as reader:
        values = reader.line_item_values(ticker)
        metrics = reader.metrics(ticker)
        gaps = None if known.loaded_at is None else company_gaps(reader, ticker, values, metrics)
        if gaps is not None and include_evidence:
            gaps["evidence"] = active_evidence(reader, ticker, values)
        changes = reader.year_end_changes(ticker)
        return _Figures(gaps, recent_revenue(values, metrics, changes),
                        [change.sentence for change in changes])
