import pytest

from solidus.panels.ports.facade import (
    FigureName,
    GridPosition,
    PanelDescription,
    PanelNotFound,
    PanelOverride,
    SeriesSpec,
    StoredPanel,
)

ALFA = "ALFA"
BRAV = "BRAV"
PLACE = GridPosition(0, 0, 6, 4)


def panel(key="sales", title="Sales", position=PLACE):
    series = SeriesSpec("revenue", figure=FigureName("line_item", "revenue"), transform="yoy_growth")
    return PanelDescription(key, "line", title, position, (series,))


def test_the_standard_template_is_the_default(store):
    default = store.default_template()

    assert (default.name, default.is_default) == ("Standard", True)
    assert store.template_named("Standard") == default
    assert store.template_named("Nothing") is None


def test_a_company_follows_the_default_template_until_told_otherwise(store):
    other = store.add_template("Other")

    assert store.template_of(ALFA) == store.default_template()
    store.follow(ALFA, other.id)

    assert store.template_of(ALFA) == other
    assert store.template_of(BRAV) == store.default_template()


def test_a_saved_panel_is_read_back_with_its_description(store):
    saved = store.save_company_panel(ALFA, panel())

    assert (saved.company, saved.template_id, saved.key, saved.position) == (ALFA, None, "sales", PLACE)
    assert saved.description == {
        "type": "line",
        "title": "Sales",
        "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"},
                    "transform": "yoy_growth"}],
    }
    assert store.panel(saved.id) == saved
    assert store.panel(saved.id + 1000) is None


def test_saving_a_company_panel_again_replaces_it(store):
    first = store.save_company_panel(ALFA, panel())
    moved = GridPosition(6, 2, 3, 3)

    again = store.save_company_panel(ALFA, panel(title="Net sales", position=moved))
    other_company = store.save_company_panel(BRAV, panel())

    assert again.id == first.id != other_company.id
    assert (again.description["title"], again.position) == ("Net sales", moved)
    assert store.panels_of_company(ALFA) == [again]


def test_saving_a_template_panel_again_replaces_it(store):
    template = store.add_template("Other")

    first = store.save_template_panel(template.id, panel())
    again = store.save_template_panel(template.id, panel(title="Net sales"))

    assert again.id == first.id
    assert (again.company, again.template_id) == (None, template.id)
    assert store.panels_of_template(template.id) == [again]


def test_replacing_a_panel_keeps_its_owner_and_key(store):
    saved = store.save_company_panel(ALFA, panel())

    replaced = store.replace_panel(saved.id, panel(key="another", title="Net sales"))

    assert (replaced.id, replaced.company, replaced.key) == (saved.id, ALFA, "sales")
    assert replaced.description["title"] == "Net sales"
    assert store.panels_of_company(ALFA) == [replaced]


def test_replacing_a_panel_that_does_not_exist_is_refused(store):
    with pytest.raises(PanelNotFound, match="no panel 4242"):
        store.replace_panel(4242, panel())


def test_a_panel_belongs_to_a_template_or_a_company(store):
    template = store.default_template()

    for template_id, company in ((None, None), (template.id, ALFA)):
        with pytest.raises(ValueError):
            store.put(StoredPanel(900, template_id, company, "sales", PLACE, {"type": "line", "title": "Sales"}))

    assert store.panels_of_company(ALFA) == []


def test_removing_a_template_removes_its_panels(store):
    template = store.add_template("Other")
    saved = store.save_template_panel(template.id, panel())
    store.override(PanelOverride(ALFA, saved.id, None, None, True))

    store.remove_template(template.id)

    assert store.panel(saved.id) is None
    assert store.panels_of_template(template.id) == []
    assert store.overrides(ALFA) == []


def test_deleting_a_panel_removes_its_overrides_and_can_be_repeated(store):
    kept = store.save_company_panel(ALFA, panel("kept"))
    gone = store.save_company_panel(ALFA, panel("gone"))
    store.override(PanelOverride(ALFA, gone.id, None, "Renamed", False))

    store.delete_panel(gone.id)
    store.delete_panel(gone.id)

    assert store.panels_of_company(ALFA) == [kept]
    assert store.overrides(ALFA) == []


def test_overrides_are_read_for_one_company(store):
    saved = store.save_template_panel(store.default_template().id, panel())
    moved = PanelOverride(ALFA, saved.id, GridPosition(1, 2, 3, 4), None, False)
    hidden = PanelOverride(BRAV, saved.id, None, "Renamed", True)

    store.override(moved)
    store.override(hidden)

    assert store.overrides(ALFA) == [moved]
    assert store.overrides(BRAV) == [hidden]


def test_a_seeded_key_is_remembered(store):
    assert store.seeded_keys() == set()

    store.mark_seeded("returns")
    store.mark_seeded("returns")

    assert store.seeded_keys() == {"returns"}
