from dataclasses import dataclass


@dataclass(frozen=True)
class YearRange:
    start: int | None
    end: int | None

    def covers(self, year: int) -> bool:
        return (self.start is None or self.start <= year) and (self.end is None or year <= self.end)

    def overlaps(self, other: "YearRange") -> bool:
        starts_before_end = self.start is None or other.end is None or self.start <= other.end
        ends_after_start = other.start is None or self.end is None or other.start <= self.end
        return starts_before_end and ends_after_start

    def without(self, other: "YearRange") -> list["YearRange"]:
        if not self.overlaps(other):
            return [self]
        remains = []
        if other.start is not None and (self.start is None or self.start < other.start):
            remains.append(YearRange(self.start, other.start - 1))
        if other.end is not None and (self.end is None or self.end > other.end):
            remains.append(YearRange(other.end + 1, self.end))
        return remains
