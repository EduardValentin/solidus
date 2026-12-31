from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from itertools import count

from solidus.threads.ports.facade import Message, QuestionScope


class InMemoryThreadStore:
    def __init__(self) -> None:
        self._ids = count(1)
        self._edits: dict[str, list[dict]] = {}
        self._messages: dict[int, Message] = {}

    def add(self, company: str, text: str, question_id: int | None, run_id: int,
            scope: QuestionScope = "company") -> Message:
        message = Message(next(self._ids), company, text, question_id, run_id, datetime.now(UTC), scope)
        self._messages[message.id] = message
        return message

    def sent_again(self, message_id: int, run_id: int) -> Message:
        again = replace(self._messages[message_id], run_id=run_id, sent_at=datetime.now(UTC))
        self._messages[message_id] = again
        return again

    def messages(self, company: str) -> list[Message]:
        return [message for _, message in sorted(self._messages.items()) if message.company == company]

    def edits(self, company: str) -> list[dict]:
        return list(self._edits.get(company, []))

    def append_edit(self, company: str, revision: int, change: dict) -> bool:
        edits = self._edits.setdefault(company, [])
        if len(edits) != revision:
            return False
        edits.append(change)
        return True
