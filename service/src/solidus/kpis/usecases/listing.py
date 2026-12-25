from collections.abc import Sequence
from dataclasses import asdict

from solidus.kernel.facade import KpiDefinition, KpiValue, period_name, WrittenPeriod
from solidus.kpis.usecases.kpi_ports import KpiPorts, loaded_company, reading
from solidus.kpis.usecases.periods import unread

MOST_KPIS = 200


def list_kpis(ports: KpiPorts, company: str, limit: int, offset: int) -> dict:
    ticker = loaded_company(ports.storage, company)
    definitions = ports.store.definitions(ticker)
    values = ports.store.values(ticker)
    start = max(offset, 0)
    page = definitions[start:start + min(max(limit, 1), MOST_KPIS)]
    with reading(ports.storage) as reader:
        waiting = {definition.name: period for definition, period in unread(page, values, reader, ticker)}
    return {
        "kpis": [_entry(definition, values, waiting.get(definition.name)) for definition in page],
        "more": max(len(definitions) - start - len(page), 0),
    }


def _entry(definition: KpiDefinition, values: Sequence[KpiValue], waiting: WrittenPeriod | None) -> dict:
    own = [value for value in values if value.name == definition.name]
    latest = max(own, key=lambda each: (each.fiscal_year, each.fiscal_quarter or 0), default=None)
    return {
        **asdict(definition),
        "values": len(own),
        "latest": None if latest is None else {"period": period_name(latest.fiscal_year, latest.fiscal_quarter),
                                               "value": latest.value, "origin": latest.origin},
        "waiting_period": None if waiting is None else period_name(waiting.fiscal_year, waiting.fiscal_quarter),
    }
