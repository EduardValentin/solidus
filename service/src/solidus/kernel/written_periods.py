import re
from dataclasses import dataclass

from solidus.kernel.figures import PeriodType

_FISCAL_YEAR = re.compile(r"FY(\d{4})", re.ASCII)
_FISCAL_QUARTER = re.compile(r"FY(\d{4}) Q([1-4])", re.ASCII)


@dataclass(frozen=True)
class WrittenPeriod:
    period_type: PeriodType
    fiscal_year: int
    fiscal_quarter: int | None


def period_name(fiscal_year: int, fiscal_quarter: int | None) -> str:
    return f"FY{fiscal_year}" if fiscal_quarter is None else f"FY{fiscal_year} Q{fiscal_quarter}"


def written_period(text: str) -> WrittenPeriod | None:
    if year := _FISCAL_YEAR.fullmatch(text):
        return WrittenPeriod("FY", int(year[1]), None)
    if quarter := _FISCAL_QUARTER.fullmatch(text):
        return WrittenPeriod("Q", int(quarter[1]), int(quarter[2]))
    return None
