from typing import Protocol


class KpiOperations(Protocol):
    def define_kpi(self, *, company: str, name: str, label: str, meaning: str, unit: str,
                   period_type: str, where_reported: str) -> dict: ...

    def record_kpi_value(self, *, company: str, name: str, period: str, number_as_written: str, scale: str,
                         document: str, passage: str, scale_passage: str | None) -> dict: ...

    def list_kpis(self, *, company: str, limit: int, offset: int) -> dict: ...
