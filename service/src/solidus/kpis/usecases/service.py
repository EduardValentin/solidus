from dataclasses import asdict

from solidus.kernel.facade import KpiDefinition, ticker_symbol
from solidus.kpis.usecases.definitions import define_kpi
from solidus.kpis.usecases.kpi_ports import KpiPorts
from solidus.kpis.usecases.listing import list_kpis
from solidus.kpis.usecases.rule_reading import read_by_rule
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

    def read_kpis_by_rule(self, *, company: str) -> dict:
        outcomes = [asdict(outcome) for outcome in read_by_rule(self._ports, company)]
        return {
            "company": ticker_symbol(company),
            "read": [_without(outcome, "reason") for outcome in outcomes if outcome["reason"] is None],
            "not_read": [_without(outcome, "value", "document")
                         for outcome in outcomes if outcome["reason"] is not None],
        }

    def list_kpis(self, *, company: str, limit: int, offset: int) -> dict:
        return list_kpis(self._ports, company, limit, offset)


def _without(outcome: dict, *keys: str) -> dict:
    return {key: value for key, value in outcome.items() if key not in keys}
