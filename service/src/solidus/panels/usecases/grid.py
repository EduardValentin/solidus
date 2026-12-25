from collections.abc import Sequence
from dataclasses import replace

from solidus.panels.ports.facade import GridPosition

GRID_COLUMNS = 12


def below(positions: Sequence[GridPosition], w: int, h: int) -> GridPosition:
    return GridPosition(0, max((_bottom(each) for each in positions), default=0), w, h)


def settled(positions: Sequence[GridPosition]) -> list[GridPosition]:
    placed = list(positions)
    before: list[GridPosition] = []
    for index in sorted(range(len(positions)), key=lambda each: (positions[each].y, positions[each].x)):
        at = positions[index]
        while blockers := [other for other in before if _overlap(at, other)]:
            at = replace(at, y=max(_bottom(other) for other in blockers))
        placed[index] = at
        before.append(at)
    return placed


def _bottom(position: GridPosition) -> int:
    return position.y + position.h


def _overlap(one: GridPosition, other: GridPosition) -> bool:
    return (one.x < other.x + other.w and other.x < one.x + one.w
            and one.y < _bottom(other) and other.y < _bottom(one))
