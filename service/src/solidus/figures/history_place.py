from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median
from typing import Literal

Position = Literal["lowest", "below_median", "at_median", "above_median", "highest"]


@dataclass(frozen=True)
class Place:
    lowest: float
    median: float
    highest: float
    position: Position


def place(values: Sequence[float]) -> Place:
    lowest, middle, highest = min(values), median(values), max(values)
    return Place(lowest, middle, highest, _position(values[-1], lowest, middle, highest))


def _position(latest: float, lowest: float, middle: float, highest: float) -> Position:
    if lowest == highest:
        return "at_median"
    if latest == lowest:
        return "lowest"
    if latest == highest:
        return "highest"
    if latest < middle:
        return "below_median"
    if latest > middle:
        return "above_median"
    return "at_median"
