from datetime import datetime, timedelta

from solidus.companies.usecases.company_ports import CompanyPorts
from solidus.kernel.facade import COLLECTION_KINDS, Job, KnownCompany

STALE_AFTER = timedelta(days=7)


def queue_collection(ports: CompanyPorts, known: KnownCompany) -> Job:
    ticker = known.company.ticker
    waiting = [job for job in ports.jobs.waiting(ticker) if job.kind in COLLECTION_KINDS]
    if waiting:
        return waiting[0]
    kind = "refresh_company" if known.loaded_at is not None else "load_company"
    return ports.jobs.enqueue_unless_waiting(kind, ticker, {})


def is_stale(known: KnownCompany, now: datetime) -> bool:
    if known.loaded_at is None:
        return False
    return now - (known.refreshed_at or known.loaded_at) > STALE_AFTER
