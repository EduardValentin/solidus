from collections.abc import Iterable

from solidus.runs.ports.facade import ModelUsage


def summed(usage: Iterable[ModelUsage]) -> tuple[ModelUsage, ...]:
    """One entry per model, in the order the models first appear."""
    totals: dict[str, ModelUsage] = {}
    for each in usage:
        before = totals.get(each.model, ModelUsage(each.model, 0, 0, 0, 0))
        totals[each.model] = ModelUsage(
            each.model,
            before.input_tokens + each.input_tokens,
            before.output_tokens + each.output_tokens,
            before.cache_read_tokens + each.cache_read_tokens,
            before.cache_write_tokens + each.cache_write_tokens,
        )
    return tuple(totals.values())
