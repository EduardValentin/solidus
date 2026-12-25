from typing import Literal, Protocol

ReplyState = Literal["waiting", "working", "done", "failed", "cancelled", "budget_reached"]


class ThreadOperations(Protocol):
    def send_message(self, *, company: str, text: str, follow_up_to: int | None = None) -> dict: ...

    def retry_message(self, *, company: str, message_id: int) -> dict: ...

    def thread(self, *, company: str, search: str | None = None, limit: int = 20, offset: int = 0) -> dict: ...
