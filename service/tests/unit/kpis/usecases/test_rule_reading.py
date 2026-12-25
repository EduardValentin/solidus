from contextlib import closing
from datetime import date

import pytest

from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import KpiValue
from solidus.kpis.usecases.facade import KpiPorts
from solidus.kpis.usecases.rule_reading import read_by_rule, RuleOutcome

EARLIER = "MINI/q1.txt"
LATEST = "MINI/q2.txt"
ROW = "Stores opened in the quarter | 41 | 38"
RELEASE = "Second quarter results\nStores opened in the quarter | 44 | 41\n"


@pytest.fixture
def ports(kpi_store, storage, documents):
    return KpiPorts(kpi_store, storage, documents)


@pytest.fixture
def save_document(storage, documents):
    def save(path, text, period_end, kind="press_release"):
        documents.add(path, text, kind)
        with closing(storage.open()) as store, store.transaction():
            store.add_document("MINI", kind, path, period_end, path)
    return save


@pytest.fixture
def earlier_value(kpi_store):
    def save(name="stores_opened", year=2026, quarter=1, **changes):
        fields = {"value": 41.0, "number_as_written": "41", "scale": "units", "document": EARLIER,
                  "passage": ROW, "passage_sha256": "0" * 64, "scale_passage": None,
                  "row_label": "Stores opened in the quarter", "cell_position": 1, "origin": "agent"}
        kpi_store.save_value(KpiValue("MINI", name, year, quarter, **{**fields, **changes}))
    return save


def left(reason, name="stores_opened", period="FY2026 Q2"):
    return RuleOutcome(name, period, None, None, reason)


def latest_value(kpi_store):
    return kpi_store.values("MINI", "stores_opened")[-1]


def test_a_value_in_the_same_row_and_cell_is_stored_with_origin_rule(define, earlier_value, save_document, ports,
                                                                      kpi_store):
    define()
    earlier_value()
    save_document(LATEST, RELEASE, date(2026, 7, 28))

    assert read_by_rule(ports, "mini") == [RuleOutcome("stores_opened", "FY2026 Q2", 44.0, LATEST, None)]
    value = latest_value(kpi_store)
    assert (value.fiscal_quarter, value.value, value.number_as_written, value.origin) == (2, 44.0, "44", "rule")
    assert (value.document, value.passage) == (LATEST, "Stores opened in the quarter | 44 | 41")
    assert (value.row_label, value.cell_position) == ("Stores opened in the quarter", 1)


def test_the_value_is_the_one_before_the_period_and_not_a_later_one(define, earlier_value, save_document, ports):
    define()
    earlier_value(quarter=1)
    earlier_value(year=2026, quarter=3, cell_position=2)
    save_document(LATEST, RELEASE, date(2026, 7, 28))

    [outcome] = read_by_rule(ports, "MINI")

    assert outcome.value == 44.0


def test_a_scale_passage_is_used_only_while_the_document_holds_it(define, earlier_value, save_document, ports,
                                                                   kpi_store):
    define(unit="USD")
    earlier_value(scale="millions", scale_passage="(Dollars in millions)")
    save_document(LATEST, "(Dollars in millions)\nStores opened in the quarter | 44 | 41\n", date(2026, 7, 28))

    read_by_rule(ports, "MINI")

    value = latest_value(kpi_store)
    assert (value.value, value.scale, value.scale_passage) == (44_000_000.0, "millions", "(Dollars in millions)")


def test_a_row_that_states_its_own_scale_is_read_once_the_scale_passage_is_gone(define, earlier_value,
                                                                              save_document, ports, kpi_store):
    define(unit="USD")
    earlier_value(scale="millions", scale_passage="(Dollars in millions)", row_label="Sales in millions")
    save_document(LATEST, "Second quarter results\nSales in millions | 44 | 41\n", date(2026, 7, 28))

    read_by_rule(ports, "MINI")

    value = latest_value(kpi_store)
    assert (value.value, value.origin, value.scale_passage) == (44_000_000.0, "rule", None)


def test_a_percent_is_not_stored_for_a_count(define, earlier_value, save_document, ports, kpi_store):
    define()
    earlier_value()
    save_document(LATEST, "Stores opened in the quarter | 5 % | 7\n", date(2026, 7, 28))

    assert read_by_rule(ports, "MINI") == [
        left('the row "Stores opened in the quarter" has a percent in cell 1, and the KPI\'s unit is count')]
    assert len(kpi_store.values("MINI")) == 1


@pytest.mark.parametrize("changes", [{"row_label": None, "cell_position": None}, None])
def test_a_kpi_quoted_from_prose_is_left_with_the_reason(define, earlier_value, save_document, ports, changes):
    define()
    if changes is not None:
        earlier_value(**changes)
    save_document(LATEST, RELEASE, date(2026, 7, 28))

    assert read_by_rule(ports, "MINI") == [left("no earlier value was read from a table row")]


def test_a_web_kpi_is_left_with_the_reason(define, ports):
    define(where_reported="web")

    assert read_by_rule(ports, "MINI") == [left("web documents are not tied to a period")]


def test_a_row_that_fails_the_quoted_figure_check_is_left(define, earlier_value, save_document, ports, kpi_store):
    define()
    earlier_value(scale="millions")
    save_document(LATEST, RELEASE, date(2026, 7, 28))

    assert read_by_rule(ports, "MINI") == [
        left("the text does not say millions; quote the heading that does in scale_passage")]
    assert len(kpi_store.values("MINI")) == 1


def test_a_row_occurring_twice_is_left(define, earlier_value, save_document, ports, kpi_store):
    define()
    earlier_value()
    save_document(LATEST, RELEASE + "Outlet Stores opened in the quarter | 44 | 41\n", date(2026, 7, 28))

    assert read_by_rule(ports, "MINI") == [left(f"the row occurs 2 times in {LATEST}")]
    assert len(kpi_store.values("MINI")) == 1


def test_a_row_not_found_names_the_document(define, earlier_value, save_document, ports):
    define()
    earlier_value()
    save_document(LATEST, "Second quarter results\n", date(2026, 7, 28))

    assert read_by_rule(ports, "MINI") == [
        left(f'the row "Stores opened in the quarter" was not found in {LATEST}')]


def test_a_document_that_cannot_be_read_leaves_the_kpi(define, earlier_value, storage, ports):
    define()
    earlier_value()
    with closing(storage.open()) as store, store.transaction():
        store.add_document("MINI", "press_release", "1", date(2026, 7, 28), "PEER/q2.txt")

    assert read_by_rule(ports, "MINI") == [left("the document is not under the company's documents folder")]


def test_an_annual_report_section_is_matched_by_its_period_end(define, earlier_value, save_document, ports):
    define(period_type="FY", where_reported="annual_report_business")
    earlier_value(year=2024, quarter=None)
    save_document("MINI/2024.txt", RELEASE, date(2024, 12, 31), "annual_report_business")
    save_document("MINI/notes.txt", RELEASE, date(2025, 12, 31), "annual_report_notes")
    save_document("MINI/2025.txt", RELEASE, date(2025, 12, 31), "annual_report_business")

    assert read_by_rule(ports, "MINI") == [RuleOutcome("stores_opened", "FY2025", 44.0, "MINI/2025.txt", None)]


def test_the_first_press_release_after_the_period_end_is_taken(define, earlier_value, save_document, ports):
    define()
    earlier_value()
    save_document("MINI/at-end.txt", RELEASE, date(2026, 6, 30))
    save_document(LATEST, RELEASE, date(2026, 7, 28))
    save_document("MINI/later.txt", RELEASE, date(2026, 9, 1))

    [outcome] = read_by_rule(ports, "MINI")

    assert outcome.document == LATEST


@pytest.mark.parametrize(("released", "taken"), [(date(2026, 10, 8), True), (date(2026, 10, 9), False)])
def test_a_press_release_more_than_100_days_later_is_not_taken(define, earlier_value, save_document, ports,
                                                               released, taken):
    define()
    earlier_value()
    save_document(LATEST, RELEASE, released)

    [outcome] = read_by_rule(ports, "MINI")

    assert outcome == (RuleOutcome("stores_opened", "FY2026 Q2", 44.0, LATEST, None) if taken
                       else left("no press_release document is saved for FY2026 Q2"))


def test_reading_twice_changes_nothing_further(define, earlier_value, save_document, ports, kpi_store):
    define()
    earlier_value()
    save_document(LATEST, RELEASE, date(2026, 7, 28))
    read_by_rule(ports, "MINI")
    values = kpi_store.values("MINI")

    assert read_by_rule(ports, "MINI") == []
    assert kpi_store.values("MINI") == values


def test_the_operation_says_what_was_and_was_not_read(define, earlier_value, save_document, service):
    define()
    define("members", label="Members", where_reported="web")
    earlier_value()
    save_document(LATEST, RELEASE, date(2026, 7, 28))

    assert service.read_kpis_by_rule(company="mini") == {
        "company": "MINI",
        "read": [{"name": "stores_opened", "period": "FY2026 Q2", "value": 44.0, "document": LATEST}],
        "not_read": [{"name": "members", "period": "FY2026 Q2", "reason": "web documents are not tied to a period"}],
    }


def test_a_company_not_loaded_is_not_found(ports):
    with pytest.raises(NotFound, match="LATER is not loaded"):
        read_by_rule(ports, "LATER")
