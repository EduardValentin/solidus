import hashlib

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


RELEASE = "MINI/release.txt"
SENTENCE = "The company opened 41 stores in the second quarter."
ROW = "Stores opened in the quarter | 1,204 | 1,100"
TEXT = f"Second quarter results\n{SENTENCE}\n{ROW}\n"


def record(service, **changes):
    request = {"company": "MINI", "name": "stores_opened", "period": "FY2026 Q2", "number_as_written": "41",
               "scale": "units", "document": RELEASE, "passage": SENTENCE, "scale_passage": None}
    return service.record_kpi_value(**{**request, **changes})


def reasons(service, **changes):
    with pytest.raises(KpiRefused) as refused:
        record(service, **changes)
    return refused.value.reasons


@pytest.fixture
def stores_opened(define, documents):
    define()
    documents.add(RELEASE, TEXT, "press_release")


def test_a_value_whose_passage_lacks_the_number_is_refused(stores_opened, service, kpi_store):
    assert reasons(service, number_as_written="42") == ("42 does not appear in the passage",)
    assert reasons(service, passage="A passage nobody wrote, with 41.") == ("the passage is not in the document",)
    assert kpi_store.values("MINI") == []


def test_recording_a_period_again_replaces_its_value(stores_opened, service, kpi_store):
    assert record(service) == {"stored": True, "period": "FY2026 Q2", "value": 41.0, "origin": "agent"}
    [first] = kpi_store.values("MINI")
    assert (first.passage, first.row_label, first.cell_position, first.document) == (SENTENCE, None, None, RELEASE)

    record(service)
    assert kpi_store.values("MINI") == [first]

    record(service, number_as_written="1,204", passage=ROW)
    [second] = kpi_store.values("MINI")
    assert (second.value, second.row_label, second.cell_position) == (1204.0, "Stores opened in the quarter", 1)


def test_a_period_written_for_the_other_period_type_is_refused(stores_opened, define, service):
    assert reasons(service, period="FY2026") == ("period must be written FY2026 Q4 for a quarterly KPI",)
    define("subscribers", period_type="FY")
    assert reasons(service, name="subscribers", period="Q2", scale="lots") == (
        "period must be written FY2026 for an annual KPI", "scale must be one of units, thousands, millions, billions")
    assert reasons(service, name="unknown", period="Q2", scale="lots") == (
        "MINI has no KPI named unknown; define it with define_kpi first",
        "scale must be one of units, thousands, millions, billions")


def test_a_document_outside_the_company_is_refused(stores_opened, service, kpi_store):
    assert reasons(service, document="PEER/release.txt") == (
        "the document is not under the company's documents folder",)
    assert kpi_store.values("MINI") == []


@pytest.mark.parametrize("kind", ["web", None])
def test_a_web_document_keeps_only_the_fingerprint(stores_opened, service, kpi_store, documents, kind):
    documents.add("MINI/web/call.md", TEXT, kind)

    record(service, document="MINI/web/call.md", number_as_written="1,204", passage=ROW,
           scale_passage="Second quarter results")

    [value] = kpi_store.values("MINI")
    assert (value.passage, value.scale_passage, value.row_label, value.cell_position) == (None, None, None, None)
    assert value.passage_sha256 == hashlib.sha256(ROW.encode()).hexdigest()
