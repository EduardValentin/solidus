import re
from dataclasses import dataclass

from solidus.kernel.facade import PeriodType

_FISCAL_YEAR = re.compile(r"FY(\d{4})", re.ASCII)
_FISCAL_QUARTER = re.compile(r"FY(\d{4}) Q([1-4])", re.ASCII)


@dataclass(frozen=True)
class TextFigurePeriod:
    period_type: PeriodType
    fiscal_year: int
    fiscal_quarter: int | None


def text_figure_period(period: str) -> TextFigurePeriod | None:
    if year := _FISCAL_YEAR.fullmatch(period):
        return TextFigurePeriod("FY", int(year[1]), None)
    if quarter := _FISCAL_QUARTER.fullmatch(period):
        return TextFigurePeriod("Q", int(quarter[1]), int(quarter[2]))
    return None
