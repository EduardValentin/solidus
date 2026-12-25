from dataclasses import replace

from solidus.kernel.facade import KpiDefinition, KpiValue

ALFA = "ALFA"
BRAV = "BRAV"


def definition(company=ALFA, name="stores_total", period_type="Q", label="Stores"):
    return KpiDefinition(company, name, label, "Stores open at the period end.", "count", period_type, "press_release")


def value(company=ALFA, name="stores_total", fiscal_year=2026, fiscal_quarter=1, amount=12.0):
    return KpiValue(company, name, fiscal_year, fiscal_quarter, amount, "12", "units", f"{company}/press.md",
                    "Stores | 12 | 11", "fingerprint", "(Stores open at period end)", "Stores", 1, "agent")


def test_a_definition_is_read_back_for_its_company(kpi_store):
    kpi_store.save_definition(definition())

    assert kpi_store.definition(ALFA, "stores_total") == definition()
    assert kpi_store.definition(BRAV, "stores_total") is None
    assert kpi_store.definition(ALFA, "members") is None
    assert kpi_store.definitions(BRAV) == []


def test_definitions_are_ordered_by_name(kpi_store):
    for name in ("stores_total", "members"):
        kpi_store.save_definition(definition(name=name))

    assert [each.name for each in kpi_store.definitions(ALFA)] == ["members", "stores_total"]


def test_defining_a_name_again_replaces_it(kpi_store):
    kpi_store.save_definition(definition())
    kpi_store.save_definition(definition(label="Stores in operation"))

    assert kpi_store.definitions(ALFA) == [definition(label="Stores in operation")]


def test_a_value_is_read_back_with_every_field(kpi_store):
    kpi_store.save_definition(definition())
    bare = replace(value(fiscal_quarter=2), passage=None, scale_passage=None, row_label=None, cell_position=None,
                   origin="rule")

    kpi_store.save_value(value())
    kpi_store.save_value(bare)

    assert kpi_store.values(ALFA) == [value(), bare]


def test_values_are_ordered_and_can_be_read_for_one_name(kpi_store):
    for name in ("stores_total", "members"):
        kpi_store.save_definition(definition(name=name))
    kpi_store.save_definition(definition(company=BRAV))
    saved = [value(fiscal_year=2026, fiscal_quarter=2), value(fiscal_year=2025, fiscal_quarter=4),
             value(name="members"), value(company=BRAV)]
    for each in saved:
        kpi_store.save_value(each)

    assert kpi_store.values(ALFA) == [saved[2], saved[1], saved[0]]
    assert kpi_store.values(ALFA, "stores_total") == [saved[1], saved[0]]
    assert kpi_store.values(ALFA, "nothing") == []


def test_recording_a_period_again_replaces_its_value(kpi_store):
    for period_type, quarter in (("Q", 4), ("FY", None)):
        name = f"stores_{period_type.lower()}"
        kpi_store.save_definition(definition(name=name, period_type=period_type))
        kpi_store.save_value(value(name=name, fiscal_quarter=quarter))
        kpi_store.save_value(value(name=name, fiscal_quarter=quarter, amount=13.0))

        assert kpi_store.values(ALFA, name) == [value(name=name, fiscal_quarter=quarter, amount=13.0)]


def test_an_annual_and_a_quarterly_period_are_separate_keys(kpi_store):
    kpi_store.save_definition(definition())
    annual, quarterly = value(fiscal_quarter=None, amount=40.0), value(fiscal_quarter=4)

    kpi_store.save_value(quarterly)
    kpi_store.save_value(annual)

    assert kpi_store.values(ALFA) == [annual, quarterly]
