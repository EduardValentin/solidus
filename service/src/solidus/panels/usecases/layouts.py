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
)
from solidus.panels.usecases.panel_rules import sizes_of
from solidus.panels.usecases.validation import described_stored_panel

TEMPLATE = "template"
COMPANY = "company"


@dataclass(frozen=True)
class CompanyLayout:
    template: LayoutTemplate
    panels: tuple[dict, ...]
    hidden: tuple[dict, ...]


@dataclass(frozen=True)
class _Placed:
    stored: StoredPanel
    override: PanelOverride | None = None

    @property
    def title(self) -> str | None:
        return (self.override and self.override.title) or self.stored.description.get("title")

    @property
    def level(self) -> Level:
        return (self.override and self.override.level) or self.stored.level

    @property
    def own_place(self) -> int | None:
        return self.stored.place if self.stored.company else self.override and self.override.place


def laid_out(store: PanelStore, company: str) -> CompanyLayout:
    template = store.template_of(company)
    overrides = {each.panel_id: each for each in store.overrides(company)}
    shared = [_Placed(stored, overrides.get(stored.id)) for stored in store.panels_of_template(template.id)]
    panels, hidden = [], []
    for each in _in_order(shared, [_Placed(stored) for stored in store.panels_of_company(company)]):
        if each.override and each.override.hidden:
            hidden.append({"id": each.stored.id, "key": each.stored.key, "title": each.title})
        else:
            panels.append(panel_answer(each.stored, level=each.level, title=each.title))
    return CompanyLayout(template, tuple(panels), tuple(hidden))


def _in_order(shared: Sequence[_Placed], own: Sequence[_Placed]) -> list[_Placed]:
    arranged = [each for each in shared if each.own_place is not None]
    by_template = sorted((each for each in shared if each.own_place is None),
                         key=lambda each: (each.stored.place, each.stored.id))
    by_own_place = sorted([*arranged, *own], key=lambda each: (each.own_place, each.stored.id))
    return by_own_place + by_template if arranged else by_template + by_own_place


def panel_answer(stored: StoredPanel, *, level: Level, title: str | None) -> dict:
    try:
        panel = described_stored_panel(stored)
        description, broken = asdict(panel), None
    except PanelRefused as refused:
        panel = PanelDescription(stored.key, stored.description.get("type"), title)
        unread = {"series": [], "stacked": False, "table": None, "argument": None}
        description, broken = unread | stored.description, str(refused)
    return description | {
        "id": stored.id,
        "key": stored.key,
        "title": title,
        "level": level,
        "sizes": {name: asdict(size) for name, size in sizes_of(panel).items()},
        "origin": COMPANY if stored.company else TEMPLATE,
        "hidden": False,
        "broken": broken,
    }
