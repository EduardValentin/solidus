from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC

from solidus.threads.ports.facade import Message
from solidus.threads.usecases.answers import is_answered

MOST_ITEMS = 50
MOST_CHARACTERS_IN_FULL = 24_000
CUT_AT = 300


@dataclass(frozen=True)
class Exchange:
    message: Message
    run: dict

    @property
    def reply(self) -> str:
        if is_answered(self.run) and self.run["result"]:
            return self.run["result"]
        return f"no answer: {self.run['status_label']}"

    @property
    def characters(self) -> int:
        return len(self.message.text) + len(self.reply)


def company_header(company: Mapping[str, object], items: Sequence[Mapping[str, object]]) -> str:
    """`company` is its entry in the answer of `list_companies`, `items` those of `read_research`."""
    collected = str(company["refreshed_at"] or company["loaded_at"])[:10]
    saved = [_item_line(item) for item in items if item["state"] != "missing"][:MOST_ITEMS]
    listed = "\n".join(["Research items:", *saved]) if saved else "Research items: none"
    return (f"Company: {company['ticker']} ({company['name']}). Depth: {company['depth']}. "
            f"Data collected: {collected}.\n{listed}")


def reply_input(header: str, earlier: Sequence[Exchange], text: str) -> str:
    """`earlier` holds the exchanges of the message's group before it, in the order asked."""
    lines = [header]
    if earlier:
        lines.append("This question so far:")
        in_full = _given_in_full(earlier)
        for index, exchange in enumerate(earlier):
            lines += _exchange_lines(exchange, index in in_full)
    return "\n".join([*lines, "The owner now writes:", text])


def _item_line(item: Mapping[str, object]) -> str:
    return f"{item['item']} {item['state']}{', needs renewal' if item['needs_renewal'] else ''}"


def _given_in_full(earlier: Sequence[Exchange]) -> set[int]:
    newest = len(earlier) - 1
    kept = {0, newest}
    characters = sum(earlier[index].characters for index in kept)
    for index in range(newest - 1, 0, -1):
        characters += earlier[index].characters
        if characters > MOST_CHARACTERS_IN_FULL:
            break
        kept.add(index)
    return kept


def _exchange_lines(exchange: Exchange, in_full: bool) -> list[str]:
    question, reply = exchange.message.text, exchange.reply
    if not in_full:
        question, reply = _cut(question), _cut(reply)
    return [f"Owner, {exchange.message.sent_at.astimezone(UTC).date().isoformat()}: {question}", f"You: {reply}"]


def _cut(text: str) -> str:
    return text if len(text) <= CUT_AT else f"{text[:CUT_AT]}…"
