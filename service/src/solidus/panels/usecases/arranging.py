from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace

from solidus.panels.ports.facade import Level, PanelOverride, PanelRefused, PanelStore, StoredPanel, Tab
from solidus.panels.usecases.layouts import in_order, panels_on_page, PlacedPanel
from solidus.panels.usecases.panel_rules import LEVEL_REASON, LEVELS, TAB_REASON, TABS
from solidus.panels.usecases.validation import is_title, TITLE_REASON

Page = dict[int, PlacedPanel]
Entry = Mapping[str, object]
NotThere = Callable[[object], str]
HiddenReasons = Callable[[PlacedPanel, Entry], list[str]]


def arrange(store: PanelStore, company: str, *, order: Sequence[object] | None,
            entries: Sequence[Entry], reset: bool) -> None:
    """Stores how a company's page is arranged, or nothing when any part is refused."""
    before = {each.stored.id: each for each in panels_on_page(store, company, store.template_of(company))}
    after = {number: _at_defaults(each) for number, each in before.items()} if reset else dict(before)
    reasons = _rearrange(after, order, entries,
                         not_there=lambda given: f"panel {given} is not on {company}'s page",
                         hidden_reasons=lambda panel, entry: _hidden_reasons(panel, entry, company))
    if reasons:
        raise PanelRefused(reasons)
    for number, panel in after.items():
        _save(store, before[number], panel)


def arranged_template(panels: Sequence[StoredPanel], template: str, *, order: Sequence[object] | None,
                      entries: Sequence[Entry]) -> tuple[list[StoredPanel], list[str]]:
    """The template's panels that change, as they become, and every reason to refuse the arrangement."""
    page = {each.id: PlacedPanel(each) for each in panels}
    reasons = _rearrange(page, order, entries,
                         not_there=lambda given: f"panel {given} is not in the layout template {template}",
                         hidden_reasons=_no_hidden_panels)
    return [page[each.id].stored for each in panels if page[each.id].stored != each], reasons


def _rearrange(page: Page, order: Sequence[object] | None, entries: Sequence[Entry], *, not_there: NotThere,
               hidden_reasons: HiddenReasons) -> list[str]:
    tabs_before = {number: each.tab for number, each in page.items()}
    reasons = _change_panels(page, entries, not_there, hidden_reasons)
    if order is not None:
        reasons += _order_reasons(page, order, not_there)
    moved = {number for number, each in page.items() if each.tab != tabs_before[number] and not each.hidden}
    if not reasons and (order is not None or moved):
        _place_in_order(page, order or (), moved)
    return list(dict.fromkeys(reasons))


def _change_panels(page: Page, entries: Sequence[Entry], not_there: NotThere,
                   hidden_reasons: HiddenReasons) -> list[str]:
    reasons, named = [], set()
    for entry in entries:
        given = entry.get("panel_id")
        number = _panel_number(given)
        if number in named:
            reasons.append(f"the same panel is named twice: {number}")
        elif number is not None:
            named.add(number)
        if number not in page:
            reasons.append(not_there(given))
        else:
            reasons += _entry_reasons(page[number], entry) + hidden_reasons(page[number], entry)
            page[number] = _changed(page[number], entry)
    return reasons


def _entry_reasons(panel: PlacedPanel, entry: Entry) -> list[str]:
    key, reasons = panel.stored.key, []
    if entry.get("level") is not None and entry["level"] not in LEVELS:
        reasons.append(f"panel {key}: {LEVEL_REASON}")
    if "title" in entry and not is_title(entry["title"]) and (panel.is_own or entry["title"] is not None):
        reasons.append(f"panel {key}: {TITLE_REASON}")
    if entry.get("tab") is not None and entry["tab"] not in TABS:
        reasons.append(f"panel {key}: {TAB_REASON}")
    return reasons


def _hidden_reasons(panel: PlacedPanel, entry: Entry, company: str) -> list[str]:
    key, hidden = panel.stored.key, entry.get("hidden", False)
    if not isinstance(hidden, bool):
        return [f"panel {key}: hidden must be true or false"]
    if hidden and panel.is_own:
        return [f"panel {key} belongs to {company} alone and cannot be hidden; remove it with remove_panel"]
    return []


def _no_hidden_panels(panel: PlacedPanel, entry: Entry) -> list[str]:
    if "hidden" not in entry:
        return []
    return [f"panel {panel.stored.key}: a template has no hidden panels; remove it with remove_panel"]


def _changed(panel: PlacedPanel, entry: Entry) -> PlacedPanel:
    if "level" in entry:
        panel = _at_level(panel, entry["level"])
    if "tab" in entry:
        panel = _on_tab(panel, entry["tab"])
    if "title" in entry:
        panel = _titled(panel, entry["title"])
    if "hidden" in entry and not panel.is_own:
        place = None if entry["hidden"] else panel.override.place
        panel = replace(panel, override=replace(panel.override, hidden=entry["hidden"], place=place))
    return panel


def _order_reasons(page: Page, order: Sequence[object], not_there: NotThere) -> list[str]:
    reasons, named = [], set()
    for given in order:
        number = _panel_number(given)
        if number in named:
            reasons.append(f"the order names the same panel twice: {number}")
        elif number is not None:
            named.add(number)
        if number not in page:
            reasons.append(not_there(given))
        elif page[number].hidden:
            reasons.append(f"the order names the hidden panel {page[number].stored.key}; "
                           "restore it in the same call or leave it out")
    return reasons


def _place_in_order(page: Page, order: Sequence[int], moved: Collection[int]) -> None:
    """A panel left out of the order keeps its turn, unless it changed tab: then it stands last."""
    left_out = [each.stored.id for each in in_order(list(page.values()))
                if not each.hidden and each.stored.id not in order]
    left_out.sort(key=lambda number: number in moved)
    for number, panel in page.items():
        if panel.hidden:
            page[number] = _at_place(panel, None)
    for place, number in enumerate([*order, *left_out], 1):
        page[number] = _at_place(page[number], place)


def _at_defaults(panel: PlacedPanel) -> PlacedPanel:
    panel = _on_tab(_at_level(panel, None), None)
    return panel if panel.is_own else _at_place(panel, None)


def _at_level(panel: PlacedPanel, level: Level | None) -> PlacedPanel:
    if panel.is_own:
        return replace(panel, stored=replace(panel.stored, level=level or panel.default_level))
    return replace(panel, override=replace(panel.override, level=level))


def _on_tab(panel: PlacedPanel, tab: Tab | None) -> PlacedPanel:
    if panel.is_own:
        return replace(panel, stored=replace(panel.stored, tab=tab or panel.default_tab))
    return replace(panel, override=replace(panel.override, tab=tab))


def _at_place(panel: PlacedPanel, place: int | None) -> PlacedPanel:
    if panel.is_own:
        return replace(panel, stored=replace(panel.stored, place=place))
    return replace(panel, override=replace(panel.override, place=place))


def _titled(panel: PlacedPanel, title: str | None) -> PlacedPanel:
    if panel.is_own:
        return replace(panel, stored=replace(panel.stored, description={**panel.stored.description, "title": title}))
    return replace(panel, override=replace(panel.override, title=title))


def _save(store: PanelStore, before: PlacedPanel, after: PlacedPanel) -> None:
    if after == before:
        return
    if not after.is_own:
        _save_override(store, after.override)
        return
    panel_id = after.stored.id
    if after.stored.place != before.stored.place:
        store.place_panel(panel_id, after.stored.place)
    if after.level != before.level:
        store.set_level(panel_id, after.level)
    if after.tab != before.tab:
        store.set_tab(panel_id, after.tab)
    if after.title != before.title:
        store.rename_panel(panel_id, after.title)


def _save_override(store: PanelStore, override: PanelOverride) -> None:
    if override == PanelOverride(override.company, override.panel_id):
        store.delete_override(override.company, override.panel_id)
    else:
        store.save_override(override)


def _panel_number(given: object) -> int | None:
    return given if type(given) is int else None
