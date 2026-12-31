from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

QuestionScope = Literal["company", "projection"]


@dataclass(frozen=True)
class Message:
    """One question or follow-up of the owner. Its reply is read from its run."""

    id: int
    company: str
    text: str
    question_id: int | None
    run_id: int
    sent_at: datetime
    scope: QuestionScope = "company"


class ThreadStore(Protocol):
    def add(self, company: str, text: str, question_id: int | None, run_id: int,
            scope: QuestionScope = "company") -> Message: ...

    def sent_again(self, message_id: int, run_id: int) -> Message:
        """Gives the message a new run and sets `sent_at` to now."""

    def messages(self, company: str) -> list[Message]:
        """Oldest id first."""

    def edits(self, company: str) -> list[dict]: ...

    def append_edit(self, company: str, revision: int, change: dict) -> bool: ...
