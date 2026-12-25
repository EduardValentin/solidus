import json
from collections.abc import Iterable
from dataclasses import asdict, astuple, dataclass
from pathlib import Path

from solidus.runs.ports.facade import ModelUsage


@dataclass(frozen=True)
class Spent:
    usage: tuple[ModelUsage, ...] = ()
    estimated_usd: float = 0.0


def used(usage: Iterable[ModelUsage]) -> tuple[ModelUsage, ...]:
    """One entry per model, without the models that used nothing."""
    models: dict[str, list[int]] = {}
    for model, *counts in map(astuple, usage):
        models[model] = [before + more for before, more in zip(models.get(model, [0] * 4), counts)]
    return tuple(ModelUsage(model, *counts) for model, counts in models.items() if any(counts))


class ConversationSpend:
    """The runtime reports a continued conversation's whole spend, so its totals are kept to tell one task's share."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def take(self, conversation: str) -> Spent:
        """The totals kept for a conversation about to be continued, which are then forgotten. It is assumed, not
        proven, that a session which does not end normally restores none; should it restore them, the next task counts
        that spend twice, never too little."""
        kept = self._kept(conversation)
        self._path(conversation).unlink(missing_ok=True)
        return kept

    def of_this_task(self, conversation: str, before: Spent, total: Spent) -> Spent:
        self._keep(conversation, total)
        # A count below the one before has started again
        if total.estimated_usd < before.estimated_usd:
            return total
        earlier = {usage.model: usage for usage in before.usage}
        return Spent(used(_less(usage, earlier.get(usage.model)) for usage in total.usage),
                     total.estimated_usd - before.estimated_usd)

    def _kept(self, conversation: str) -> Spent:
        path = self._path(conversation)
        if not path.is_file():
            return Spent()
        kept = json.loads(path.read_text(encoding="utf-8"))
        return Spent(tuple(ModelUsage(**usage) for usage in kept["usage"]), kept["estimated_usd"])

    def _keep(self, conversation: str, total: Spent) -> None:
        path = self._path(conversation)
        path.parent.mkdir(parents=True, exist_ok=True)
        unfinished = path.with_suffix(".tmp")
        unfinished.write_text(json.dumps(asdict(total)), encoding="utf-8")
        unfinished.replace(path)

    def _path(self, conversation: str) -> Path:
        return self._directory / f"{conversation}.json"


def _less(total: ModelUsage, before: ModelUsage | None) -> ModelUsage:
    if before is None:
        return total
    model, *counts = astuple(total)
    return ModelUsage(model, *(max(count - earlier, 0) for count, earlier in zip(counts, astuple(before)[1:])))
