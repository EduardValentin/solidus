from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from solidus.threads.ports.facade import Message


@dataclass(frozen=True)
class Group:
    """One question of the owner: the original message, then its follow-ups in the order asked."""

    messages: tuple[Message, ...]

    @property
    def question(self) -> Message:
        return self.messages[0]

    @property
    def newest(self) -> Message:
        return self.messages[-1]

    @property
    def last_sent(self) -> Message:
        return last_sent(self.messages)

    def before(self, message: Message) -> tuple[Message, ...]:
        return tuple(each for each in self.messages if each.id < message.id)


def grouped(messages: Sequence[Message]) -> list[Group]:
    """Latest activity first. `messages` are one company's, oldest id first."""
    by_question: dict[int, list[Message]] = {}
    for message in messages:
        by_question.setdefault(question_id_of(message), []).append(message)
    groups = [Group(tuple(each)) for each in by_question.values()]
    return sorted(groups, key=lambda group: _sent_order(group.last_sent), reverse=True)


def question_id_of(message: Message) -> int:
    return message.id if message.question_id is None else message.question_id


def last_sent(messages: Sequence[Message]) -> Message:
    return max(messages, key=_sent_order)


def matching(groups: Sequence[Group], search: str | None, reply_text: Callable[[Message], str | None],
             titles: Mapping[str, str] | None = None) -> list[Group]:
    """The groups in which a question or a reply holds `search`, whatever its case and spacing."""
    wanted = _normal(search)
    if not wanted:
        return list(groups)
    return [group for group in groups
            if wanted in _normal((titles or {}).get(f"title:{group.question.id}"))
            or any(wanted in _normal(message.text) or wanted in _normal(reply_text(message))
                   for message in group.messages)]


def _sent_order(message: Message) -> tuple[datetime, int]:
    return message.sent_at, message.id


def _normal(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()
