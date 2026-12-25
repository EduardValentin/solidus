from collections import Counter

from solidus.collection.ports.facade import Storage
from solidus.companies.ports.facade import CompanySigns
from solidus.kernel.facade import period_name
from solidus.kpis.ports.facade import KpiStore
from solidus.kpis.usecases.kpi_ports import reading
from solidus.kpis.usecases.periods import waiting


class KpiSignSource:
    def __init__(self, store: KpiStore, storage: Storage) -> None:
        self._store = store
        self._storage = storage

    def signs(self, company: str) -> CompanySigns:
        if not self._store.definitions(company):
            return CompanySigns(None, ())
        with reading(self._storage) as reader:
            unread_kpis = waiting(self._store, reader, company)
        counts = Counter(period for _, period in unread_kpis)
        return CompanySigns(None, tuple(
            f"{period_name(period.fiscal_year, period.fiscal_quarter)} filed, "
            f"{counts[period]} {'KPI' if counts[period] == 1 else 'KPIs'} not yet read"
            for period in sorted(counts, key=lambda each: each.period_type)
        ))
