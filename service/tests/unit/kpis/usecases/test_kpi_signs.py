from solidus.companies.ports.facade import CompanySigns
from solidus.kernel.facade import KpiValue
from solidus.kpis.usecases.facade import KpiSignSource


def signs(kpi_store, storage):
    return KpiSignSource(kpi_store, storage).signs("MINI")


def value(name, year, quarter):
    return KpiValue("MINI", name, year, quarter, 5.0, "5", "units", "MINI/release.txt", "passage", "0" * 64,
                    None, None, None, "agent")


def test_a_new_period_without_kpi_values_is_waiting(define, kpi_store, storage):
    for name in ("alpha", "beta", "gamma"):
        define(name)
    define("yearly", period_type="FY")
    kpi_store.save_value(value("alpha", 2026, 1))

    assert signs(kpi_store, storage) == CompanySigns(
        None, ("FY2025 filed, 1 KPI not yet read", "FY2026 Q2 filed, 3 KPIs not yet read"))

    for name in ("alpha", "beta", "gamma"):
        kpi_store.save_value(value(name, 2026, 2))
    kpi_store.save_value(value("yearly", 2025, None))

    assert signs(kpi_store, storage) == CompanySigns(None, ())


def test_a_company_with_no_kpi_waits_for_nothing(kpi_store, storage):
    def refuse_to_open():
        raise AssertionError("the line items were read")

    storage.open_read_only = refuse_to_open

    assert signs(kpi_store, storage) == CompanySigns(None, ())
