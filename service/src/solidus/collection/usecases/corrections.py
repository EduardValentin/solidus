from collections.abc import Callable, Sequence
from dataclasses import dataclass

from solidus.kernel.facade import Breakdown, BreakdownExample, GapEvidence, LineItemMapping, MappingExample, NotReportedDeclaration


@dataclass(frozen=True)
class Corrections:
    mappings: Sequence[LineItemMapping] = ()
    declarations: Sequence[NotReportedDeclaration] = ()
    breakdowns: Sequence[Breakdown] = ()
    evidence: tuple[GapEvidence, ...] = ()


@dataclass(frozen=True)
class SharedExamples:
    mappings: frozenset[MappingExample]
    breakdowns: frozenset[BreakdownExample]


@dataclass(frozen=True)
class SavedRules:
    company: Corrections
    shared: SharedExamples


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
