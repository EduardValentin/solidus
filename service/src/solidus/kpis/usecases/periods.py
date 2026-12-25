from collections.abc import Sequence
from datetime import date

from solidus.collection.ports.facade import StoreReader
from solidus.kernel.facade import KpiDefinition, KpiValue, WrittenPeriod
from solidus.kpis.ports.facade import KpiStore


def written(fiscal_year: int, fiscal_quarter: int | None) -> str:
    return f"FY{fiscal_year}" if fiscal_quarter is None else f"FY{fiscal_year} Q{fiscal_quarter}"


def period_ends(reader: StoreReader, company: str) -> dict[WrittenPeriod, date]:
    ends: dict[WrittenPeriod, date] = {}
    for row in reader.line_item_values(company):
        if row.value is None:
            continue
        period = WrittenPeriod(row.period_type, row.fiscal_year, row.fiscal_quarter)
        ends[period] = max(row.period_end, ends.get(period, row.period_end))
    return ends


def period_end(reader: StoreReader, company: str, period: WrittenPeriod) -> date | None:
    return period_ends(reader, company).get(period)


def latest_period(reader: StoreReader, company: str, period_type: str) -> WrittenPeriod | None:
    periods = (period for period in period_ends(reader, company) if period.period_type == period_type)
    return max(periods, key=lambda each: (each.fiscal_year, each.fiscal_quarter or 0), default=None)


def unread(definitions: Sequence[KpiDefinition], values: Sequence[KpiValue], reader: StoreReader,
           company: str) -> list[tuple[KpiDefinition, WrittenPeriod]]:
    read = {(value.name, value.fiscal_year, value.fiscal_quarter) for value in values}
    latest = {period_type: latest_period(reader, company, period_type)
              for period_type in {definition.period_type for definition in definitions}}
    return [
        (definition, period)
        for definition in definitions
        if (period := latest[definition.period_type]) is not None
        and (definition.name, period.fiscal_year, period.fiscal_quarter) not in read
    ]


def waiting(store: KpiStore, reader: StoreReader, company: str) -> list[tuple[KpiDefinition, WrittenPeriod]]:
    return unread(store.definitions(company), store.values(company), reader, company)
