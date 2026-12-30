from typing import Annotated

from mcp.server import MCPServer
from pydantic import Field

from solidus.interfaces.mcp.answers import answer, Result
from solidus.interfaces.mcp.registration import tool_registration
from solidus.interfaces.mcp.run_scope import OWNER_ONLY, READS, RunGate
from solidus.interfaces.wire.facade import descriptions
from solidus.threads.ports.facade import QuestionScope, ThreadOperations

Company = Annotated[str, Field(description=descriptions.COMPANY)]


def register(server: MCPServer, operations: ThreadOperations, gate: RunGate) -> None:
    described = tool_registration(server, gate)

    @described(descriptions.SEND_MESSAGE, scope=OWNER_ONLY)
    def send_message(
        company: Company,
        text: Annotated[str, Field(description=descriptions.MESSAGE_TEXT)],
        scope: Annotated[QuestionScope | None, Field(description=descriptions.QUESTION_SCOPE)] = None,
        follow_up_to: Annotated[int | None, Field(description=descriptions.FOLLOW_UP_TO)] = None,
    ) -> Result:
        return answer("send_message", lambda: operations.send_message(
            company=company, text=text, follow_up_to=follow_up_to, scope=scope))

    @described(descriptions.RETRY_MESSAGE, scope=OWNER_ONLY)
    def retry_message(
        company: Company, message_id: Annotated[int, Field(description=descriptions.MESSAGE_ID)],
    ) -> Result:
        return answer("retry_message", lambda: operations.retry_message(company=company, message_id=message_id))

    @described(descriptions.THREAD, scope=READS)
    def thread(
        company: Company,
        scope: Annotated[QuestionScope, Field(description=descriptions.QUESTION_SCOPE)] = "company",
        search: Annotated[str | None, Field(description=descriptions.THREAD_SEARCH)] = None,
        limit: Annotated[int, Field(description=descriptions.THREAD_LIMIT)] = 20,
        offset: Annotated[int, Field(description=descriptions.THREAD_OFFSET)] = 0,
    ) -> Result:
        return answer("thread", lambda: operations.thread(company=company, search=search, limit=limit,
                                                          offset=offset, scope=scope))
