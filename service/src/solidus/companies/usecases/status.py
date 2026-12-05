from solidus.companies.ports.facade import CompanySigns
from solidus.companies.usecases.answers import job_answer, moment
from solidus.companies.usecases.company_ports import CompanyPorts, reading
from solidus.companies.usecases.gaps import company_gaps
from solidus.kernel.facade import KnownCompany

DEPTHS = ("loaded", "researched", "projected")
BANK_CODES = range(6000, 6200)
INSURER_CODES = range(6300, 6412)
BANK_WARNING = "a bank's statements do not fit the standard rows"
INSURER_WARNING = "an insurer's statements do not fit the standard rows"
NOT_LOADED = CompanySigns(None, ())


def list_entry(ports: CompanyPorts, known: KnownCompany) -> dict:
    return _entry(ports, known, _signs(ports, known))


def company_status(ports: CompanyPorts, known: KnownCompany) -> dict:
    signs = _signs(ports, known)
    return {**_entry(ports, known, signs), "gaps": _gaps(ports, known), "waiting": list(signs.waiting)}


def industry_warning(sic: str | None) -> str | None:
    if sic is None or not sic.isdecimal():
        return None
    code = int(sic)
    if code in BANK_CODES:
        return BANK_WARNING
    if code in INSURER_CODES:
        return INSURER_WARNING
    return None


def _entry(ports: CompanyPorts, known: KnownCompany, signs: CompanySigns) -> dict:
    company = known.company
    return {
        "ticker": company.ticker,
        "name": company.name,
        "favourite": known.favourite,
        "depth": signs.depth,
        "loaded_at": moment(known.loaded_at),
        "refreshed_at": moment(known.refreshed_at),
        "warning": industry_warning(company.sic),
        "jobs": [job_answer(job) for job in ports.jobs.waiting(company.ticker)],
    }


def _signs(ports: CompanyPorts, known: KnownCompany) -> CompanySigns:
    if known.loaded_at is None:
        return NOT_LOADED
    reported = [source.signs(known.company.ticker) for source in ports.signs]
    depths = ["loaded", *(signs.depth for signs in reported if signs.depth is not None)]
    waiting = tuple(text for signs in reported for text in signs.waiting)
    return CompanySigns(max(depths, key=DEPTHS.index), waiting)


def _gaps(ports: CompanyPorts, known: KnownCompany) -> dict | None:
    if known.loaded_at is None:
        return None
    with reading(ports) as reader:
        return company_gaps(reader, known.company.ticker)
