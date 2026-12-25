from solidus.kernel.facade import KpiDefinition, ticker_symbol
from solidus.kpis.usecases.definitions import define_kpi
from solidus.kpis.usecases.kpi_ports import KpiPorts
from solidus.kpis.usecases.listing import list_kpis
from solidus.kpis.usecases.values import record_kpi_value, ValueRequest


class KpiService:
    def __init__(self, ports: KpiPorts) -> None:
        self._ports = ports

    def define_kpi(self, *, company: str, name: str, label: str, meaning: str, unit: str, period_type: str,
                   where_reported: str) -> dict:
        return define_kpi(self._ports, KpiDefinition(
            ticker_symbol(company), name, label, meaning, unit, period_type, where_reported))

    def record_kpi_value(self, *, company: str, name: str, period: str, number_as_written: str, scale: str,
                         document: str, passage: str, scale_passage: str | None) -> dict:
        return record_kpi_value(self._ports, ValueRequest(
            company, name, period, number_as_written, scale, document, passage, scale_passage))

    def list_kpis(self, *, company: str, limit: int, offset: int) -> dict:
        return list_kpis(self._ports, company, limit, offset)
