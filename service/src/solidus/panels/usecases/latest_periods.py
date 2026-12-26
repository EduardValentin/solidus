from datetime import date

from solidus.collection.ports.facade import StoreReader
from solidus.panels.usecases.periods import Period, period_label, time_order


def latest_period(reader: StoreReader, company: str, period_type: str) -> Period | None:
    periods = [(row.fiscal_year, row.fiscal_quarter)
               for row in (*reader.line_item_values(company), *reader.metrics(company))
               if row.period_type == period_type]
    return max(periods, key=time_order, default=None)


def period_ends(reader: StoreReader, company: str) -> dict[Period, date]:
    return {(row.fiscal_year, row.fiscal_quarter): row.period_end for row in reader.line_item_values(company)
            if row.period_type in ("FY", "Q")}


def latest_periods(reader: StoreReader, company: str) -> dict[str, dict | None]:
    return {period_type: _named(reader, company, period_type) for period_type in ("FY", "Q")}


def _named(reader: StoreReader, company: str, period_type: str) -> dict | None:
    latest = latest_period(reader, company, period_type)
    if latest is None:
        return None
    end = next((row.period_end for row in reader.line_item_values(company)
                if (row.period_type, row.fiscal_year, row.fiscal_quarter) == (period_type, *latest)), None)
    return {"label": period_label(latest), "period_end": None if end is None else end.isoformat()}
