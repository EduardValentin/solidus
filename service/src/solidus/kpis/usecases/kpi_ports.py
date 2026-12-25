from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass

from solidus.collection.ports.facade import Storage, StoreReader
from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import ticker_symbol
from solidus.kpis.ports.facade import KpiStore, ReadDocument


@dataclass(frozen=True)
class KpiPorts:
    store: KpiStore
    storage: Storage
    read_document: ReadDocument


@contextmanager
def reading(storage: Storage) -> Iterator[StoreReader]:
    with closing(storage.open_read_only()) as reader, reader.transaction():
        yield reader


def loaded_company(storage: Storage, company: str) -> str:
    ticker = ticker_symbol(company)
    with reading(storage) as reader:
        known = reader.known_company(ticker)
    if known is None or known.loaded_at is None:
        raise NotFound(f"{ticker} is not loaded; load it with request_load first")
    return ticker
