from collections.abc import Callable

from solidus.companies.usecases.collection_requests import queue_collection
from solidus.companies.usecases.company_ports import CompanyPorts, reading, require_known
from solidus.kernel.facade import ticker_symbol, WAITING_STATUSES

WAIT_SECONDS = 5.0
MAX_WAITS = 360


def refresh_and_wait(ports: CompanyPorts, ticker: str, wait: Callable[[float], None]) -> str:
    ticker = ticker_symbol(ticker)
    job = queue_collection(ports, require_known(ports, ticker))
    waits = 0
    while (job := ports.jobs.get(job.id)).status in WAITING_STATUSES:
        if waits == MAX_WAITS:
            raise RuntimeError(
                f"the refresh of {ticker} is still working after 30 minutes; continue the run when it has ended")
        wait(WAIT_SECONDS)
        waits += 1
    if job.status == "failed":
        raise RuntimeError(f"the refresh of {ticker} failed: {job.error}; continue the run when a refresh works")
    with reading(ports) as reader:
        period_end = max(value.period_end for value in reader.line_item_values(ticker))
    return f"collected through {period_end.isoformat()}"
