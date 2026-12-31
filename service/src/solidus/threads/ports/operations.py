from typing import Literal, Protocol

from solidus.threads.ports.thread_store import QuestionScope

ReplyState = Literal["waiting", "working", "done", "failed", "cancelled", "budget_reached"]


class ThreadOperations(Protocol):
    def send_message(self, *, company: str, text: str, follow_up_to: int | None = None,
                     scope: QuestionScope | None = None) -> dict: ...

    def retry_message(self, *, company: str, message_id: int) -> dict: ...

    def thread(self, *, company: str, search: str | None = None, limit: int = 20, offset: int = 0,
               scope: QuestionScope = "company") -> dict: ...

    def notebook(self, *, company: str) -> dict: ...

    def save_edit(self, *, company: str, revision: int, change: dict) -> dict: ...
