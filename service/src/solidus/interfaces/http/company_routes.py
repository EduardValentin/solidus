from typing import Annotated

from fastapi import APIRouter, Path, Query
from pydantic import BaseModel, Field, StrictBool

from solidus.companies.ports.facade import CompanyOperations
from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.company_models import (
    CompanyEntry,
    CompanyStatus,
    FavouriteAnswer,
    JobAnswer,
    PeerAnswer,
    SearchMatch,
)
from solidus.interfaces.wire.facade import descriptions

COMPANY_PATH = "/companies/{ticker}"

Company = Annotated[str, Path(description=descriptions.COMPANY)]
Peer = Annotated[str, Path(description=descriptions.PEER)]
JobNumber = Annotated[int, Path(alias="id", description=descriptions.JOB_ID)]


class FavouriteMark(BaseModel):
    favourite: StrictBool = Field(description=descriptions.FAVOURITE_MARK)


def build_router(operations: CompanyOperations) -> APIRouter:
    router = APIRouter()

    @router.get("/companies", response_model=list[CompanyEntry], **described(descriptions.LIST_COMPANIES))
    def list_companies() -> list[Result]:
        return answer("list_companies", operations.list_companies)

    @router.get("/companies/search", response_model=list[SearchMatch], **described(descriptions.SEARCH_COMPANIES))
    def search_companies(
        query: Annotated[str, Query(description=descriptions.SEARCH_QUERY)] = "",
    ) -> list[Result]:
        return answer("search_companies", lambda: operations.search_companies(query=query))

    @router.post(f"{COMPANY_PATH}/load", response_model=JobAnswer, **described(descriptions.REQUEST_LOAD))
    def request_load(ticker: Company) -> Result:
        return answer("request_load", lambda: operations.request_load(ticker=ticker))

    @router.post(f"{COMPANY_PATH}/refresh", response_model=JobAnswer, **described(descriptions.REQUEST_REFRESH))
    def request_refresh(ticker: Company) -> Result:
        return answer("request_refresh", lambda: operations.request_refresh(ticker=ticker))

    @router.get(COMPANY_PATH, response_model=CompanyStatus, **described(descriptions.OPEN_COMPANY))
    def open_company(ticker: Company) -> Result:
        return answer("open_company", lambda: operations.open_company(ticker=ticker))

    @router.put(f"{COMPANY_PATH}/favourite", response_model=FavouriteAnswer, **described(descriptions.SET_FAVOURITE))
    def set_favourite(ticker: Company, mark: FavouriteMark) -> Result:
        return answer("set_favourite", lambda: operations.set_favourite(ticker=ticker, favourite=mark.favourite))

    @router.put(f"{COMPANY_PATH}/peers/{{peer}}", response_model=PeerAnswer, **described(descriptions.ADD_PEER))
    def add_peer(ticker: Company, peer: Peer) -> Result:
        return answer("add_peer", lambda: operations.add_peer(ticker=ticker, peer=peer))

    @router.delete(f"{COMPANY_PATH}/peers/{{peer}}", response_model=PeerAnswer, response_model_exclude_unset=True,
                   **described(descriptions.REMOVE_PEER))
    def remove_peer(ticker: Company, peer: Peer) -> Result:
        return answer("remove_peer", lambda: operations.remove_peer(ticker=ticker, peer=peer))

    @router.get("/jobs/{id}", response_model=JobAnswer, **described(descriptions.JOB))
    def job(job_id: JobNumber) -> Result:
        return answer("job", lambda: operations.job(job_id=job_id))

    return router
