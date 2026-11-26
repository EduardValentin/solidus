from collections.abc import Callable, Sequence
from dataclasses import dataclass

from research_data.domain.records import Breakdown, LineItemMapping, NotReportedDeclaration


@dataclass(frozen=True)
class Corrections:
    mappings: Sequence[LineItemMapping] = ()
    declarations: Sequence[NotReportedDeclaration] = ()
    breakdowns: Sequence[Breakdown] = ()


def with_extra[T: (LineItemMapping, Breakdown)](
    saved: Sequence[T], extra: Sequence[T], key: Callable[[T], str],
) -> list[T]:
    kept = list(saved)
    for new in extra:
        kept = [
            remain for old in kept
            for remain in (old.without_years_of(new) if key(old) == key(new) else [old])
        ]
    return [*kept, *extra]
