from solidus.kernel.facade import KpiDefinition, ticker_symbol
from solidus.kpis.usecases.definitions import define_kpi
from solidus.kpis.usecases.kpi_ports import KpiPorts
from solidus.kpis.usecases.listing import list_kpis


class KpiService:
    def __init__(self, ports: KpiPorts) -> None:
        self._ports = ports

    def define_kpi(self, *, company: str, name: str, label: str, meaning: str, unit: str, period_type: str,
                   where_reported: str) -> dict:
        return define_kpi(self._ports, KpiDefinition(
            ticker_symbol(company), name, label, meaning, unit, period_type, where_reported))

    def list_kpis(self, *, company: str, limit: int, offset: int) -> dict:
        return list_kpis(self._ports, company, limit, offset)
