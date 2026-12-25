from collections.abc import Sequence
from dataclasses import asdict, dataclass

from solidus.panels.ports.facade import (
    LayoutTemplate,
    Level,
    PanelOverride,
    PanelRefused,
    PanelStore,
    StoredPanel,
)
from solidus.panels.usecases.validation import described_stored_panel

TEMPLATE = "template"
COMPANY = "company"


@dataclass(frozen=True)
class CompanyLayout:
    template: LayoutTemplate
    panels: tuple[dict, ...]
    hidden: tuple[dict, ...]


def laid_out(store: PanelStore, company: str) -> CompanyLayout:
    template = store.template_of(company)
    overrides = {each.panel_id: each for each in store.overrides(company)}
    panels, hidden = [], []
    for stored in _by_place(store.panels_of_template(template.id)):
        override = overrides.get(stored.id, PanelOverride(company, stored.id, None, None, None, False))
        title = override.title or stored.description.get("title")
        if override.hidden:
            hidden.append({"id": stored.id, "key": stored.key, "title": title})
        else:
            panels.append(panel_answer(stored, origin=TEMPLATE, level=override.level or stored.level, title=title))
    panels += [panel_answer(stored, origin=COMPANY, level=stored.level, title=stored.description.get("title"))
               for stored in _by_place(store.panels_of_company(company))]
    return CompanyLayout(template, tuple(panels), tuple(hidden))


def _by_place(panels: Sequence[StoredPanel]) -> list[StoredPanel]:
    return sorted(panels, key=lambda panel: (panel.place, panel.id))


def panel_answer(stored: StoredPanel, *, origin: str, level: Level, title: str | None) -> dict:
    try:
        description, broken = asdict(described_stored_panel(stored)), None
    except PanelRefused as refused:
        unread = {"series": [], "stacked": False, "table": None, "argument": None}
        description, broken = unread | stored.description, str(refused)
    return description | {
        "id": stored.id,
        "key": stored.key,
        "title": title,
        "level": level,
        "origin": origin,
        "hidden": False,
        "broken": broken,
    }
