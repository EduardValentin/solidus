from dataclasses import replace

import pytest

from solidus.panels.ports.facade import (
    FigureName,
    PanelDescription,
    PanelNotFound,
    PanelOverride,
    SeriesSpec,
    StoredPanel,
)

ALFA = "ALFA"
BRAV = "BRAV"


def panel(key="sales", title="Sales", level="trend", tab="overview"):
    series = SeriesSpec("revenue", figure=FigureName("line_item", "revenue"), transform="yoy_growth")
    return PanelDescription(key, "line", title, level, (series,), tab=tab)


def test_the_standard_template_is_the_default(store):
    default = store.default_template()

    assert (default.name, default.is_default) == ("Standard", True)
    assert store.template_named("Standard") == default
    assert store.template_named("Nothing") is None


def test_a_company_follows_the_default_template_until_told_otherwise(store):
    other = store.create_template("Other")

    assert store.template_of(ALFA) == store.default_template()
    store.follow_template(ALFA, other.id)

    assert store.template_of(ALFA) == other
    assert store.template_of(BRAV) == store.default_template()


def test_a_created_template_is_listed_after_the_earlier_ones(store):
    standard = store.default_template()
    second, third = store.create_template("Retail"), store.create_template("Banks")

    assert (second.name, second.is_default) == ("Retail", False)
    assert store.templates() == [standard, second, third]
    assert store.template(second.id) == second
    assert store.template(4242) is None


def test_a_template_is_renamed(store):
    template = store.create_template("Retail")

    store.rename_template(template.id, "Shops")

    assert store.template(template.id) == replace(template, name="Shops")
    assert store.template_named("Retail") is None
    with pytest.raises(PanelNotFound, match="no layout template 4242"):
        store.rename_template(4242, "Shops")


def test_a_new_default_unmarks_the_old_one(store):
    standard, other = store.default_template(), store.create_template("Other")
    store.follow_template(BRAV, other.id)

    store.make_default(other.id)
    store.make_default(other.id)

    assert store.templates() == [replace(standard, is_default=False), replace(other, is_default=True)]
    assert store.template_of(ALFA) == store.default_template() == replace(other, is_default=True)
    assert store.followers(other.id) == [BRAV]


def test_a_default_that_does_not_exist_leaves_the_old_one(store):
    standard = store.default_template()

    with pytest.raises(PanelNotFound, match="no layout template 4242"):
        store.make_default(4242)

    assert store.default_template() == standard


def test_deleting_a_template_returns_its_companies_to_the_default(store):
    other = store.create_template("Other")
    store.follow_template(ALFA, other.id)
    store.follow_template(BRAV, other.id)

    store.delete_template(other.id)
    store.delete_template(other.id)

    assert store.templates() == [store.default_template()]
    assert store.template_of(ALFA) == store.template_of(BRAV) == store.default_template()
    assert store.followers(other.id) == []


def test_a_company_follows_the_template_chosen_for_it(store):
    first, second = store.create_template("First"), store.create_template("Second")
    store.follow_template(BRAV, second.id)
    store.follow_template(ALFA, first.id)

    store.follow_template(ALFA, second.id)

    assert store.template_of(ALFA) == second
    assert store.followers(first.id) == []
    assert store.followers(second.id) == [ALFA, BRAV]


def test_following_the_default_leaves_no_row(store):
    other = store.create_template("Other")
    store.follow_template(ALFA, other.id)

    store.follow_template(ALFA, None)
    store.follow_template(ALFA, None)

    assert store.template_of(ALFA) == store.default_template()
    assert store.followers(other.id) == store.followers(store.default_template().id) == []


def test_overrides_outside_a_template_are_deleted(store):
    standard, other = store.default_template(), store.create_template("Other")
    outside = store.save_template_panel(standard.id, panel(), 1)
    inside = store.save_template_panel(other.id, panel(), 1)
    kept, theirs = PanelOverride(ALFA, inside.id, 2), PanelOverride(BRAV, outside.id, 3)
    for override in (PanelOverride(ALFA, outside.id, 4), kept, theirs):
        store.save_override(override)

    store.delete_overrides_outside(ALFA, other.id)

    assert store.overrides(ALFA) == [kept]
    assert store.overrides(BRAV) == [theirs]


def test_a_template_panel_is_arranged_in_its_own_row(store):
    template = store.default_template()
    first, second = (store.save_template_panel(template.id, panel(key), 1) for key in ("first", "second"))
    override = PanelOverride(ALFA, first.id, 4, "glance", "Renamed", False)
    store.save_override(override)

    store.arrange_template_panel(first.id, place=9, level="all_data", tab="statements", title="Turnover")

    assert store.panel(first.id) == replace(
        first, place=9, level="all_data", tab="statements", description=first.description | {"title": "Turnover"})
    assert store.panel(second.id) == second
    assert store.overrides(ALFA) == [override]


def test_a_company_panel_is_not_arranged_as_a_templates(store):
    own = store.save_company_panel(ALFA, panel())

    for panel_id in (own.id, 4242):
        with pytest.raises(PanelNotFound, match=f"no template panel {panel_id}"):
            store.arrange_template_panel(panel_id, place=9, level="glance", tab="overview", title="Turnover")

    assert store.panel(own.id) == own


def test_a_saved_panel_is_read_back_with_its_description(store):
    saved = store.save_company_panel(ALFA, panel())

    assert (saved.company, saved.template_id, saved.key) == (ALFA, None, "sales")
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

    again = store.save_company_panel(ALFA, panel(title="Net sales"))
    other_company = store.save_company_panel(BRAV, panel())

    assert again.id == first.id != other_company.id
    assert again.description["title"] == "Net sales"
    assert store.panels_of_company(ALFA) == [again]


def test_saving_a_template_panel_again_replaces_it(store):
    template = store.create_template("Other")

    first = store.save_template_panel(template.id, panel(), 1)
    again = store.save_template_panel(template.id, panel(title="Net sales"), 2)

    assert again.id == first.id
    assert (again.company, again.template_id, again.place) == (None, template.id, 2)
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
            store.put(StoredPanel(900, template_id, company, "sales", 1, "trend", "overview", {"type": "line", "title": "Sales"}))

    assert store.panels_of_company(ALFA) == []


def test_removing_a_template_removes_its_panels(store):
    template = store.create_template("Other")
    saved = store.save_template_panel(template.id, panel(), 1)
    store.save_override(PanelOverride(ALFA, saved.id, None, None, None, True))

    store.delete_template(template.id)

    assert store.panel(saved.id) is None
    assert store.panels_of_template(template.id) == []
    assert store.overrides(ALFA) == []


def test_deleting_a_panel_removes_its_overrides_and_can_be_repeated(store):
    kept = store.save_company_panel(ALFA, panel("kept"))
    gone = store.save_company_panel(ALFA, panel("gone"))
    store.save_override(PanelOverride(ALFA, gone.id, None, None, "Renamed", False))

    store.delete_panel(gone.id)
    store.delete_panel(gone.id)

    assert store.panels_of_company(ALFA) == [kept]
    assert store.overrides(ALFA) == []


def test_a_panel_keeps_its_place_and_level(store):
    template = store.default_template()

    shared = store.save_template_panel(template.id, panel(level="glance"), 7)
    own = store.save_company_panel(ALFA, panel(level="all_data"))

    assert (shared.place, shared.level) == (7, "glance")
    assert store.panel(shared.id) == shared
    assert own.level == "all_data"
    assert store.panel(own.id) == own


def test_a_new_company_panel_stands_last(store):
    other = store.create_template("Other")
    store.save_template_panel(other.id, panel(), 40)
    assert store.save_company_panel(ALFA, panel("alone")).place == 1

    shared = store.save_template_panel(store.default_template().id, panel(), 5)
    after_the_template = store.save_company_panel(ALFA, panel("second"))
    after_its_own = store.save_company_panel(ALFA, panel("third"))
    store.save_override(PanelOverride(ALFA, shared.id, 12, None, None, False))
    after_the_override = store.save_company_panel(ALFA, panel("fourth"))
    store.follow_template(BRAV, other.id)

    assert (after_the_template.place, after_its_own.place, after_the_override.place) == (6, 7, 13)
    assert store.save_company_panel(BRAV, panel()).place == 41


def test_saving_again_keeps_the_place_and_the_level(store):
    own = store.save_company_panel(ALFA, panel(level="glance"))
    store.save_company_panel(ALFA, panel("later"))
    shared = store.save_template_panel(store.default_template().id, panel(level="all_data"), 3)

    again = store.save_company_panel(ALFA, panel(title="Net sales", level=None))
    replaced = store.replace_panel(own.id, panel(title="Turnover", level=None))
    shared_again = store.save_template_panel(store.default_template().id, panel(level=None), 3)

    assert (again.place, again.level) == (replaced.place, replaced.level) == (own.place, "glance")
    assert shared_again == shared
    assert store.save_company_panel(ALFA, panel(level="trend")).level == "trend"
    assert store.replace_panel(own.id, panel(level="all_data")).level == "all_data"


def test_a_company_panels_level_is_set_alone(store):
    own = store.save_company_panel(ALFA, panel(level="trend"))
    theirs = store.save_company_panel(BRAV, panel(level="trend"))

    store.set_level(own.id, "all_data")

    assert store.panel(own.id) == replace(own, level="all_data")
    assert store.panel(theirs.id) == theirs


def test_the_level_of_a_template_panel_is_not_set_for_one_company(store):
    shared = store.save_template_panel(store.default_template().id, panel(), 1)

    for panel_id in (shared.id, 4242):
        with pytest.raises(PanelNotFound, match=f"no company panel {panel_id}"):
            store.set_level(panel_id, "glance")

    assert store.panel(shared.id) == shared


def test_saving_an_override_again_replaces_it(store):
    saved = store.save_template_panel(store.default_template().id, panel(), 1)
    first = PanelOverride(ALFA, saved.id, 4, "glance", "Renamed", True)
    second = PanelOverride(ALFA, saved.id, None, "all_data", None, False)

    store.save_override(first)
    assert store.overrides(ALFA) == [first]
    store.save_override(second)
    store.save_override(second)

    assert store.overrides(ALFA) == [second]


def test_a_deleted_override_returns_the_panel_to_its_template(store):
    saved = store.save_template_panel(store.default_template().id, panel(), 1)
    theirs = PanelOverride(BRAV, saved.id, 2, "glance", None, False)
    store.save_override(PanelOverride(ALFA, saved.id, 4, "all_data", "Renamed", True))
    store.save_override(theirs)

    store.delete_override(ALFA, saved.id)
    store.delete_override(ALFA, saved.id)

    assert store.overrides(ALFA) == []
    assert store.overrides(BRAV) == [theirs]
    assert store.panel(saved.id) == saved


def test_a_panel_is_placed_and_renamed_in_its_own_row(store):
    own = store.save_company_panel(ALFA, panel())
    theirs = store.save_company_panel(BRAV, panel())

    store.place_panel(own.id, 9)
    store.rename_panel(own.id, "Turnover")

    assert store.panel(own.id) == replace(own, place=9, description=own.description | {"title": "Turnover"})
    assert store.panel(theirs.id) == theirs


def test_a_template_panel_is_not_placed_or_renamed_for_one_company(store):
    shared = store.save_template_panel(store.default_template().id, panel(), 1)

    for panel_id in (shared.id, 4242):
        with pytest.raises(PanelNotFound, match=f"no company panel {panel_id}"):
            store.place_panel(panel_id, 9)
        with pytest.raises(PanelNotFound, match=f"no company panel {panel_id}"):
            store.rename_panel(panel_id, "Turnover")

    assert store.panel(shared.id) == shared


def test_an_override_of_one_company_leaves_another_alone(store):
    saved = store.save_template_panel(store.default_template().id, panel(), 1)
    enlarged = PanelOverride(ALFA, saved.id, None, "all_data", None, False)
    hidden = PanelOverride(BRAV, saved.id, None, None, "Renamed", True)

    store.save_override(enlarged)
    assert store.overrides(BRAV) == []
    store.save_override(hidden)

    assert store.overrides(ALFA) == [enlarged]
    assert store.overrides(BRAV) == [hidden]
    assert store.panel(saved.id) == saved


def test_a_seeded_key_is_remembered(store):
    assert store.seeded_keys() == set()

    store.mark_seeded("returns")
    store.mark_seeded("returns")

    assert store.seeded_keys() == {"returns"}


def test_a_panel_keeps_its_tab_until_told_another(store):
    own = store.save_company_panel(ALFA, panel(tab="peers"))
    shared = store.save_template_panel(store.default_template().id, panel(tab="insiders"), 1)

    again = store.save_company_panel(ALFA, panel(level=None, tab=None))
    replaced = store.replace_panel(own.id, panel(level=None, tab=None))
    shared_again = store.save_template_panel(store.default_template().id, panel(level=None, tab=None), 1)

    assert own.tab == again.tab == replaced.tab == "peers"
    assert shared_again == shared
    assert store.replace_panel(own.id, panel(tab="cash-debt")).tab == "cash-debt"


def test_a_company_panels_tab_is_set_alone(store):
    own = store.save_company_panel(ALFA, panel())
    shared = store.save_template_panel(store.default_template().id, panel(), 1)

    store.set_tab(own.id, "statements")

    assert store.panel(own.id) == replace(own, tab="statements")
    with pytest.raises(PanelNotFound, match=f"no company panel {shared.id}"):
        store.set_tab(shared.id, "statements")


def test_an_override_keeps_its_tab(store):
    saved = store.save_template_panel(store.default_template().id, panel(), 1)
    moved = PanelOverride(ALFA, saved.id, tab="peers")

    store.save_override(moved)

    assert store.overrides(ALFA) == [moved]
