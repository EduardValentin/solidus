from collections.abc import Iterable

from solidus.kernel.facade import LineItemValue
from solidus.research_items.ports.facade import RenewedBy, Stamp


def latest_stamp(values: Iterable[LineItemValue]) -> Stamp | None:
    values = list(values)
    fiscal_years = [value.fiscal_year for value in values if value.period_type == "FY"]
    if not fiscal_years:
        return None
    return Stamp(max(value.period_end for value in values), max(fiscal_years))


def needs_renewal(renewed_by: RenewedBy, item: Stamp, latest: Stamp) -> bool:
    if renewed_by == "quarter":
        return latest.period_end > item.period_end
    if renewed_by == "annual_report":
        return latest.annual_fiscal_year > item.annual_fiscal_year
    return False
