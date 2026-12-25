from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.companies.ports.facade import CompanyOperations
from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import READS, RunGate, writes
from solidus.interfaces.wire.facade import descriptions

Company = Annotated[str, Field(description=descriptions.COMPANY)]


def register(server: MCPServer, operations: CompanyOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.LIST_COMPANIES, scope=READS)
    def list_companies() -> Result:
        return answer("list_companies", lambda: {"companies": operations.list_companies()})

    @described(descriptions.SEARCH_COMPANIES, scope=READS)
    def search_companies(query: Annotated[str, Field(description=descriptions.SEARCH_QUERY)]) -> Result:
        return answer("search_companies", lambda: {"matches": operations.search_companies(query=query)})

    @described(descriptions.REQUEST_LOAD, scope=writes("ticker"))
    def request_load(ticker: Company) -> Result:
        return answer("request_load", lambda: operations.request_load(ticker=ticker))

    @described(descriptions.REQUEST_REFRESH, scope=writes("ticker"))
    def request_refresh(ticker: Company) -> Result:
        return answer("request_refresh", lambda: operations.request_refresh(ticker=ticker))

    @described(descriptions.OPEN_COMPANY, scope=READS)
    def open_company(ticker: Company) -> Result:
        return answer("open_company", lambda: operations.open_company(ticker=ticker))

    @described(descriptions.SET_FAVOURITE, scope=writes("ticker"))
    def set_favourite(
        ticker: Company,
        favourite: Annotated[bool, Field(description=descriptions.FAVOURITE_MARK)],
    ) -> Result:
        return answer("set_favourite", lambda: operations.set_favourite(ticker=ticker, favourite=favourite))

    @described(descriptions.ADD_PEER, scope=writes("ticker"))
    def add_peer(ticker: Company, peer: Annotated[str, Field(description=descriptions.PEER)]) -> Result:
        return answer("add_peer", lambda: operations.add_peer(ticker=ticker, peer=peer))

    @described(descriptions.REMOVE_PEER, scope=writes("ticker"))
    def remove_peer(ticker: Company, peer: Annotated[str, Field(description=descriptions.PEER)]) -> Result:
        return answer("remove_peer", lambda: operations.remove_peer(ticker=ticker, peer=peer))

    @described(descriptions.JOB, scope=READS)
    def job(job_id: Annotated[int, Field(description=descriptions.JOB_ID)]) -> Result:
        return answer("job", lambda: operations.job(job_id=job_id))
