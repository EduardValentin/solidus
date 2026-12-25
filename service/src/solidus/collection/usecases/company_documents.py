from contextlib import closing

from solidus.kernel.facade import CompanyDocument, SavedDocument
from solidus.collection.ports.facade import CompanyDocumentRefused, StoreReader
from solidus.collection.usecases.context import documents_folder, ServiceContext
from solidus.collection.usecases.web_documents import WEB_KIND

MAXIMUM_DOCUMENT_BYTES = 50 * 1024 * 1024


def company_document(context: ServiceContext, ticker: str, document: str, *,
                     maximum_bytes: int = MAXIMUM_DOCUMENT_BYTES) -> CompanyDocument:
    path, text = _file_text(context, ticker, document, maximum_bytes)
    with closing(context.read_store()) as store:
        saved = saved_document(store, path)
    return CompanyDocument(path, text, None if saved is None else saved.kind)


def saved_document(store: StoreReader, path: str) -> SavedDocument | None:
    documents = store.documents_at(path)
    return next((document for document in documents if document.kind == WEB_KIND), documents[0] if documents else None)


def _is_inside(folder: str, path: str) -> bool:
    return path == folder or path.startswith(f"{folder}/")


def _file_text(context: ServiceContext, ticker: str, document: str, maximum_bytes: int) -> tuple[str, str]:
    folder = context.files.resolved(documents_folder(ticker))
    path = context.files.resolved(document)
    if document.startswith("/") or folder is None or path is None or not _is_inside(folder, path):
        raise CompanyDocumentRefused("the document is not under the company's documents folder")
    size = context.files.size(path)
    if size is None:
        raise CompanyDocumentRefused("the document does not exist")
    if size > maximum_bytes:
        raise CompanyDocumentRefused("the document is too large to verify")
    try:
        return path, context.files.read(path).decode("utf-8", errors="replace")
    except OSError:
        raise CompanyDocumentRefused("the document does not exist") from None
