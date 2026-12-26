from collections.abc import Sequence
from dataclasses import asdict, dataclass

from solidus.panels.ports.facade import (
    LayoutTemplate,
    Level,
    PanelDescription,
    PanelOverride,
    PanelRefused,
    PanelStore,
    StoredPanel,
    Tab,
)
from solidus.panels.usecases.basis import basis_of
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.panel_rules import DEFAULT_TAB, rule_of, sizes_of, TAB_LABELS, TABS
from solidus.panels.usecases.validation import described_stored_panel

TEMPLATE = "template"
COMPANY = "company"


@dataclass(frozen=True)
class CompanyLayout:
    template: LayoutTemplate
    tabs: tuple[dict, ...]
    panels: tuple[dict, ...]
    hidden: tuple[dict, ...]
    defaults: tuple[dict, ...]


@dataclass(frozen=True)
class PlacedPanel:
    """A panel on a company's page, where a template's panel has an override, blank when nothing was changed.
    A panel in its owner's arrangement, a company's own or a template's, has none."""

    stored: StoredPanel
    override: PanelOverride | None = None

    @property
    def is_own(self) -> bool:
        return self.override is None

    @property
    def title(self) -> str | None:
        return (self.override and self.override.title) or self.stored.description.get("title")

    @property
    def level(self) -> Level:
        return (self.override and self.override.level) or self.stored.level

    @property
    def tab(self) -> Tab:
        return (self.override and self.override.tab) or self.stored.tab

    @property
    def default_tab(self) -> Tab:
        return DEFAULT_TAB if self.is_own else self.stored.tab

    @property
    def default_level(self) -> Level:
        return rule_of(self.stored.description.get("type")).default_level if self.is_own else self.stored.level

    @property
    def own_place(self) -> int | None:
        return self.stored.place if self.is_own else self.override.place

    @property
    def hidden(self) -> bool:
        return self.override is not None and self.override.hidden


def laid_out(store: PanelStore, company: str, held: HeldFigures) -> CompanyLayout:
    template = store.template_of(company)
    page = panels_on_page(store, company, template)
    panels, hidden = [], []
    for each in in_order(page):
        if each.hidden:
            hidden.append({"id": each.stored.id, "key": each.stored.key, "title": each.title, "level": each.level,
                           "tab": each.tab})
        else:
            panels.append(panel_answer(each.stored, held, level=each.level, tab=each.tab, title=each.title))
    defaults = [{"id": each.stored.id, "level": each.default_level, "tab": each.default_tab}
                for each in _in_default_order(page)]
    tabs = tuple({"key": tab, "label": TAB_LABELS[tab]} for tab in TABS)
    return CompanyLayout(template, tabs, tuple(panels), tuple(hidden), tuple(defaults))


def panels_on_page(store: PanelStore, company: str, template: LayoutTemplate) -> list[PlacedPanel]:
    overrides = {each.panel_id: each for each in store.overrides(company)}
    shared = [PlacedPanel(stored, overrides.get(stored.id, PanelOverride(company, stored.id)))
              for stored in store.panels_of_template(template.id)]
    return [*shared, *(PlacedPanel(stored) for stored in store.panels_of_company(company))]


def in_order(page: Sequence[PlacedPanel]) -> list[PlacedPanel]:
    if all(each.is_own or each.own_place is None for each in page):
        return _in_default_order(page)
    placed = sorted((each for each in page if each.own_place is not None),
                    key=lambda each: (each.own_place, each.stored.id))
    return placed + _in_default_order([each for each in page if each.own_place is None])


def _in_default_order(page: Sequence[PlacedPanel]) -> list[PlacedPanel]:
    return sorted(page, key=lambda each: (each.is_own, each.stored.place, each.stored.id))


def panel_answer(stored: StoredPanel, held: HeldFigures | None, *, level: Level, tab: Tab, title: str | None) -> dict:
    """A panel as its owner arranged it. What its periods are is known only with the figures a company has."""
    try:
        panel = described_stored_panel(stored)
        description, basis, broken = asdict(panel), None if held is None else basis_of(panel, held), None
    except PanelRefused as refused:
        panel = PanelDescription(stored.key, stored.description.get("type"), title)
        unread = {"series": [], "stacked": False, "table": None, "argument": None}
        description, basis, broken = unread | stored.description, None, str(refused)
    return description | {
        "id": stored.id,
        "key": stored.key,
        "title": title,
        "level": level,
        "tab": tab,
        "basis": basis,
        "sizes": {name: asdict(size) for name, size in sizes_of(panel, tab).items()},
        "origin": COMPANY if stored.company else TEMPLATE,
        "hidden": False,
        "broken": broken,
    }
