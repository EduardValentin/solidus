from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime

from solidus.collection.ports.facade import SecParsing, SecSource, Storage, Store, StoreReader
from solidus.companies.ports.facade import CompanySignSource, NotFound
from solidus.jobs.ports.facade import JobRequests
from solidus.kernel.facade import KnownCompany


@dataclass(frozen=True)
class CompanyPorts:
    sec: SecSource
    parser: SecParsing
    storage: Storage
    jobs: JobRequests
    signs: Sequence[CompanySignSource]
    now: Callable[[], datetime]


@contextmanager
def reading(ports: CompanyPorts) -> Iterator[StoreReader]:
    with closing(ports.storage.open_read_only()) as reader, reader.transaction():
        yield reader


@contextmanager
def writing_company(ports: CompanyPorts, ticker: str) -> Iterator[Store]:
    with closing(ports.storage.open()) as store, store.transaction():
        store.lock_company(ticker)
        yield store


def known_company(ports: CompanyPorts, ticker: str) -> KnownCompany | None:
    with reading(ports) as reader:
        return reader.known_company(ticker)


def require_known(ports: CompanyPorts, ticker: str) -> KnownCompany:
    known = known_company(ports, ticker)
    if known is None:
        raise NotFound(f"{ticker} is not loaded")
    return known
