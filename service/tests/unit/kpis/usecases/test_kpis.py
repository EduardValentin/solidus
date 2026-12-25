import pytest

from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import KpiValue
from solidus.kpis.ports.facade import KpiRefused


def stored(name="stores_opened", year=2026, quarter=1, value=5.0):
    return KpiValue("MINI", name, year, quarter, value, str(value), "units", "MINI/release.txt", "passage", "0" * 64,
                    None, None, None, "agent")


def listed(service, limit=50, offset=0):
    return service.list_kpis(company="MINI", limit=limit, offset=offset)


def test_defining_stores_no_value(define, service, kpi_store):
    definition = define()

    assert definition == {"company": "MINI", "name": "stores_opened", "label": "Stores opened",
                          "meaning": "Stores opened in the period.", "unit": "count", "period_type": "Q",
                          "where_reported": "press_release"}
    assert kpi_store.values("MINI") == []
    assert listed(service) == {
        "kpis": [{**definition, "values": 0, "latest": None, "waiting_period": "FY2026 Q2"}], "more": 0}


def test_every_reason_is_returned_at_once(define, service, kpi_store):
    with pytest.raises(KpiRefused) as refused:
        define("Stores", label=" ", meaning="word " * 41, unit="stores", period_type="TTM", where_reported="blog")

    assert refused.value.reasons == (
        "name must be lower-case letters, digits and underscores, starting with a letter, at most 60 characters, "
        "such as stores_opened",
        "label is required: give the name a reader sees, such as Stores opened",
        "meaning is required: give one sentence of at most 40 words that says what the KPI counts",
        "unit must be one of USD, USD per share, percent, count",
        "period_type must be one of FY, Q",
        "where_reported must be one of press_release, annual_report_business, "
        "annual_report_management_discussion, annual_report_notes, web",
    )
    assert kpi_store.definitions("MINI") == []


def test_a_unit_cannot_change_once_values_exist(define, kpi_store):
    define()
    define(unit="percent")
    kpi_store.save_value(stored())

    with pytest.raises(KpiRefused) as refused:
        define(unit="count")
    assert refused.value.reasons == (
        "stores_opened has values recorded in percent per Q; define a KPI with another name to change its unit "
        "or period type",)

    with pytest.raises(KpiRefused):
        define(unit="percent", period_type="FY")

    assert define(unit="percent", label="Renamed")["label"] == "Renamed"


def test_a_company_not_loaded_is_not_found(define, service):
    message = "LATER is not loaded; load it with request_load first"
    with pytest.raises(NotFound, match=message):
        define(company="LATER", unit="stores")
    with pytest.raises(NotFound, match=message):
        service.list_kpis(company="later", limit=50, offset=0)


def test_the_list_is_bounded_and_says_how_many_more(define, service, kpi_store):
    for name in ("alpha", "beta", "gamma"):
        define(name)
    for value in (stored("beta", 2026, 2, 7.0), stored("beta", 2026, 1, 5.0)):
        kpi_store.save_value(value)

    page = listed(service, limit=1, offset=1)

    assert page["more"] == 1
    [beta] = page["kpis"]
    assert (beta["name"], beta["values"], beta["waiting_period"]) == ("beta", 2, None)
    assert beta["latest"] == {"period": "FY2026 Q2", "value": 7.0, "origin": "agent"}
    assert len(listed(service, limit=0)["kpis"]) == 1
    assert len(listed(service, limit=500, offset=-3)["kpis"]) == 3
