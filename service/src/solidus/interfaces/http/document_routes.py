from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Path, Query, Response

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.document_models import DocumentLines, DocumentList, DocumentPassages, DocumentView
from solidus.interfaces.wire.facade import descriptions
from solidus.research_items.ports.facade import DocumentOperations

Company = Annotated[str, Path(description=descriptions.COMPANY)]
Kind = Annotated[str | None, Query(description=descriptions.DOCUMENT_KIND)]


def build_router(operations: DocumentOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/companies/{ticker}/documents", response_model=DocumentList,
                **described(descriptions.LIST_DOCUMENTS))
    def list_documents(
        ticker: Company,
        kind: Kind = None,
        limit: Annotated[int, Query(description=descriptions.DOCUMENT_LIMIT)] = 50,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("list_documents", lambda: operations.list_documents(
            company=ticker, kind=kind, limit=limit, offset=offset))

    @router.get("/companies/{ticker}/documents/search", response_model=DocumentPassages,
                **described(descriptions.SEARCH_DOCUMENTS))
    def search_documents(
        ticker: Company,
        query: Annotated[str, Query(description=descriptions.DOCUMENT_QUERY)],
        kind: Kind = None,
        path: Annotated[str | None, Query(description=descriptions.SEARCHED_PATH)] = None,
        limit: Annotated[int, Query(description=descriptions.PASSAGE_LIMIT)] = 20,
        offset: Annotated[int, Query(description=descriptions.OFFSET)] = 0,
    ) -> Result:
        return answer("search_documents", lambda: operations.search_documents(
            company=ticker, query=query, kind=kind, path=path, limit=limit, offset=offset))

    @router.get("/companies/{ticker}/documents/lines", response_model=DocumentLines,
                **described(descriptions.READ_DOCUMENT))
    def read_document(
        ticker: Company,
        path: Annotated[str, Query(description=descriptions.DOCUMENT_PATH)],
        from_line: Annotated[int, Query(description=descriptions.FROM_LINE)] = 1,
        to_line: Annotated[int | None, Query(description=descriptions.TO_LINE)] = None,
    ) -> Result:
        return answer("read_document", lambda: operations.read_document(
            company=ticker, path=path, from_line=from_line, to_line=to_line))

    @router.get("/companies/{ticker}/documents/view", response_model=DocumentView,
                responses={200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}},
                **described("Opens a listed source with its filing layout and statement year when available."))
    def view_document(ticker: Company, path: Annotated[str, Query(description=descriptions.DOCUMENT_PATH)]) -> Result:
        view = answer("view_document", lambda: operations.view_document(company=ticker, path=path))
        if isinstance(view, dict) and "pdf" in view:
            return Response(view["pdf"], media_type="application/pdf", headers={
                "X-Content-Type-Options": "nosniff", "Content-Disposition": "inline",
                "X-Document-URL": quote(view["url"]), "Cache-Control": "private, no-store",
            })
        return view

    return router
