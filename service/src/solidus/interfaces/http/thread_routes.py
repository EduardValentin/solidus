from typing import Annotated

from fastapi import APIRouter, Path, Query

from solidus.interfaces.http.answers import answer, described, Result
from solidus.interfaces.http.thread_models import EditRequest, EditSaved, Notebook, MessageSend, SentMessage, Thread
from solidus.interfaces.wire.facade import descriptions
from solidus.threads.ports.facade import QuestionScope, ThreadOperations

Company = Annotated[str, Path(description=descriptions.COMPANY)]


def build_router(operations: ThreadOperations) -> APIRouter:
    router = APIRouter()

    @router.post("/companies/{ticker}/thread", response_model=SentMessage, **described(descriptions.SEND_MESSAGE))
    def send_message(ticker: Company, request: MessageSend) -> Result:
        return answer("send_message", lambda: operations.send_message(
            company=ticker, text=request.text, follow_up_to=request.follow_up_to, scope=request.scope))

    @router.post("/companies/{ticker}/thread/{message_id}/retry", response_model=SentMessage,
                 **described(descriptions.RETRY_MESSAGE))
    def retry_message(
        ticker: Company, message_id: Annotated[int, Path(description=descriptions.MESSAGE_ID)],
    ) -> Result:
        return answer("retry_message", lambda: operations.retry_message(company=ticker, message_id=message_id))

    @router.get("/companies/{ticker}/thread", response_model=Thread, **described(descriptions.THREAD))
    def thread(
        ticker: Company,
        scope: Annotated[QuestionScope, Query(description=descriptions.QUESTION_SCOPE)] = "company",
        search: Annotated[str | None, Query(description=descriptions.THREAD_SEARCH)] = None,
        limit: Annotated[int, Query(description=descriptions.THREAD_LIMIT)] = 20,
        offset: Annotated[int, Query(description=descriptions.THREAD_OFFSET)] = 0,
    ) -> Result:
        return answer("thread", lambda: operations.thread(company=ticker, search=search, limit=limit,
                                                          offset=offset, scope=scope))

    @router.get("/companies/{ticker}/notebook", response_model=Notebook,
                **described("Read personal revisions and notes in order."))
    def notebook(ticker: Company) -> Result:
        return answer("notebook", lambda: operations.notebook(company=ticker))

    @router.post("/companies/{ticker}/notebook", response_model=EditSaved,
                 **described("Save one personal edit against the last revision read."))
    def save_edit(ticker: Company, request: EditRequest) -> Result:
        return answer("save_edit", lambda: operations.save_edit(
            company=ticker, revision=request.revision, change=request.change.model_dump()))

    return router
