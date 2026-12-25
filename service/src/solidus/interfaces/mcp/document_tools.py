from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate
from solidus.interfaces.wire.facade import descriptions
from solidus.research_items.ports.facade import DocumentOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]
Kind = Annotated[str | None, Field(description=descriptions.DOCUMENT_KIND)]
Offset = Annotated[int, Field(description=descriptions.OFFSET)]


def register(server: MCPServer, operations: DocumentOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.LIST_DOCUMENTS, scope=READS)
    def list_documents(
        company: Company,
        kind: Kind = None,
        limit: Annotated[int, Field(description=descriptions.DOCUMENT_LIMIT)] = 50,
        offset: Offset = 0,
    ) -> Result:
        return answer("list_documents", lambda: operations.list_documents(
            company=company, kind=kind, limit=limit, offset=offset))

    @described(descriptions.SEARCH_DOCUMENTS, scope=READS)
    def search_documents(
        company: Company,
        query: Annotated[str, Field(description=descriptions.DOCUMENT_QUERY)],
        kind: Kind = None,
        path: Annotated[str | None, Field(description=descriptions.SEARCHED_PATH)] = None,
        limit: Annotated[int, Field(description=descriptions.PASSAGE_LIMIT)] = 20,
        offset: Offset = 0,
    ) -> Result:
        return answer("search_documents", lambda: operations.search_documents(
            company=company, query=query, kind=kind, path=path, limit=limit, offset=offset))

    @described(descriptions.READ_DOCUMENT, scope=READS)
    def read_document(
        company: Company,
        path: Annotated[str, Field(description=descriptions.DOCUMENT_PATH)],
        from_line: Annotated[int, Field(description=descriptions.FROM_LINE)] = 1,
        to_line: Annotated[int | None, Field(description=descriptions.TO_LINE)] = None,
    ) -> Result:
        return answer("read_document", lambda: operations.read_document(
            company=company, path=path, from_line=from_line, to_line=to_line))
