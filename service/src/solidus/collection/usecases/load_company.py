from collections.abc import Callable
from contextlib import closing

from solidus.collection.ports.facade import DatabaseBusy
from solidus.collection.usecases.collect_company import collect_company
from solidus.collection.usecases.context import ServiceContext
from solidus.collection.usecases.documents import collect_documents
from solidus.collection.usecases.prices import collect_price
from solidus.kernel.facade import Job, JobFailed

STATEMENTS = "collecting statements"
DOCUMENTS = "collecting documents and insider transactions"
PRICE = "collecting the price and share splits"


def load_company(context: ServiceContext, job: Job, note: Callable[[str], None]) -> None:
    for text, failure_of in _STEPS:
        note(text)
        failure = failure_of(context, job.company)
        if failure is not None:
            raise JobFailed(failure)
    _mark_loaded(context, job.company)


def _statements_failure(context: ServiceContext, ticker: str) -> str | None:
    receipt = collect_company(context, ticker=ticker)
    return receipt.reason if receipt.status == "failed" else None


def _documents_failure(context: ServiceContext, ticker: str) -> str | None:
    receipt = collect_documents(context, ticker=ticker)
    return receipt.reason if receipt.status == "failed" else None


def _price_failure(context: ServiceContext, ticker: str) -> str | None:
    receipt = collect_price(context, ticker=ticker)
    return receipt["reason"] if receipt["status"] == "failed" else None


def _mark_loaded(context: ServiceContext, ticker: str) -> None:
    try:
        with closing(context.store()) as store, store.transaction():
            store.lock_company(ticker)
            store.mark_loaded(ticker, context.now())
    except DatabaseBusy as error:
        raise JobFailed(str(error)) from error


_STEPS = (
    (STATEMENTS, _statements_failure),
    (DOCUMENTS, _documents_failure),
    (PRICE, _price_failure),
)
