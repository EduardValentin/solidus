from solidus.companies.ports.facade import NotFound
from solidus.companies.usecases import following
from solidus.companies.usecases.admission import admit
from solidus.companies.usecases.answers import job_answer
from solidus.companies.usecases.collection_requests import is_stale, queue_collection
from solidus.companies.usecases.company_ports import CompanyPorts, known_company, reading, require_known
from solidus.companies.usecases.search import search_listed
from solidus.companies.usecases.status import company_status, list_entry
from solidus.kernel.facade import ticker_symbol


class CompanyService:
    def __init__(self, ports: CompanyPorts) -> None:
        self._ports = ports

    def list_companies(self) -> list[dict]:
        with reading(self._ports) as reader:
            known = reader.known_companies()
        ordered = sorted(known, key=lambda each: (not each.favourite, each.company.ticker))
        return [list_entry(self._ports, company) for company in ordered]

    def search_companies(self, *, query: str) -> list[dict]:
        if not query.strip():
            return []
        listed = self._ports.parser.listed_companies(self._ports.sec.company_tickers())
        with reading(self._ports) as reader:
            loaded = {known.company.ticker for known in reader.known_companies() if known.loaded_at is not None}
        return [{"ticker": match.ticker, "name": match.name, "loaded": match.ticker in loaded}
                for match in search_listed(listed, query)]

    def request_load(self, *, ticker: str) -> dict:
        ticker = ticker_symbol(ticker)
        known = known_company(self._ports, ticker) or admit(self._ports, ticker)
        return job_answer(queue_collection(self._ports, known))

    def request_refresh(self, *, ticker: str) -> dict:
        known = require_known(self._ports, ticker_symbol(ticker))
        return job_answer(queue_collection(self._ports, known))

    def open_company(self, *, ticker: str) -> dict:
        known = require_known(self._ports, ticker_symbol(ticker))
        if is_stale(known, self._ports.now()):
            queue_collection(self._ports, known)
        return company_status(self._ports, known)

    def set_favourite(self, *, ticker: str, favourite: bool) -> dict:
        ticker = ticker_symbol(ticker)
        if favourite:
            following.mark_favourite(self._ports, ticker)
        else:
            following.unmark_favourite(self._ports, ticker)
        return {"ticker": ticker, "favourite": favourite}

    def add_peer(self, *, ticker: str, peer: str) -> dict:
        ticker, peer = ticker_symbol(ticker), ticker_symbol(peer)
        job = following.add_peer(self._ports, ticker, peer)
        return {"ticker": ticker, "peer": peer, "linked": True, "job": None if job is None else job_answer(job)}

    def remove_peer(self, *, ticker: str, peer: str) -> dict:
        ticker, peer = ticker_symbol(ticker), ticker_symbol(peer)
        following.remove_peer(self._ports, ticker, peer)
        return {"ticker": ticker, "peer": peer, "linked": False}

    def job(self, *, job_id: int) -> dict:
        job = self._ports.jobs.get(job_id)
        if job is None:
            raise NotFound(f"no job {job_id}")
        return job_answer(job)
