from solidus.companies.usecases.admission import admit
from solidus.companies.usecases.collection_requests import queue_collection
from solidus.companies.usecases.company_ports import CompanyPorts, known_company, require_known, writing_company
from solidus.kernel.facade import Job


def mark_favourite(ports: CompanyPorts, ticker: str) -> None:
    require_known(ports, ticker)
    with writing_company(ports, ticker) as store:
        store.mark_favourite(ticker)


def unmark_favourite(ports: CompanyPorts, ticker: str) -> None:
    require_known(ports, ticker)
    with writing_company(ports, ticker) as store:
        store.unmark_favourite(ticker)


def add_peer(ports: CompanyPorts, ticker: str, peer: str) -> Job | None:
    if peer == ticker:
        raise ValueError(f"{ticker} cannot be its own peer")
    require_known(ports, ticker)
    known_peer = known_company(ports, peer) or admit(ports, peer)
    with writing_company(ports, ticker) as store:
        store.link_peer(ticker, peer)
    if known_peer.loaded_at is not None:
        return None
    return queue_collection(ports, known_peer)


def remove_peer(ports: CompanyPorts, ticker: str, peer: str) -> None:
    require_known(ports, ticker)
    with writing_company(ports, ticker) as store:
        store.unlink_peer(ticker, peer)
