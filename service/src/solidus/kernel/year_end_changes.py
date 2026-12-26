from dataclasses import dataclass
from datetime import date, timedelta

from solidus.kernel.written_periods import period_name


@dataclass(frozen=True)
class YearEndChange:
    """Two fiscal years in a row that end on different days of the year, because the company moved its year end."""
    year_before: int
    ended: date
    year_after: int
    started: date
    ended_after: date

    @property
    def transition_start(self) -> date:
        return self.ended + timedelta(days=1)

    @property
    def transition_end(self) -> date:
        return self.started - timedelta(days=1)

    @property
    def transition(self) -> str | None:
        """The days in neither fiscal year, or nothing when the later year follows straight on."""
        if self.transition_end < self.transition_start:
            return None
        return f"{_day(self.transition_start)} to {_day(self.transition_end)}"

    @property
    def sentence(self) -> str:
        before, after = period_name(self.year_before, None), period_name(self.year_after, None)
        moved = (f"The fiscal year end moved from {self.ended.day} {self.ended:%B} "
                 f"to {self.ended_after.day} {self.ended_after:%B}")
        if self.transition is None:
            return f"{moved} between {before} and {after}. No growth of annual figures is given across the change."
        return (f"{moved}. The transition period, {self.transition}, lies between {before} and {after} and is part of "
                "neither. No growth of annual figures is given across it.")

    @property
    def short_sentence(self) -> str:
        before, after = period_name(self.year_before, None), period_name(self.year_after, None)
        if self.transition is None:
            return f"The year end moved between {before} and {after}, so no growth is given from one to the other."
        return f"The year end moved: {self.transition} is in neither {before} nor {after}."

    def lies_between(self, earlier: date, later: date) -> bool:
        return earlier < self.started <= later


def _day(day: date) -> str:
    return f"{day.day} {day:%b} {day.year}"
