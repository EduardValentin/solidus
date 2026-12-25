from dataclasses import asdict, dataclass

from solidus.panels.ports.facade import (
    GridPosition,
    LayoutTemplate,
    PanelOverride,
    PanelRefused,
    PanelStore,
    StoredPanel,
)
from solidus.panels.usecases.grid import settled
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
    origin: str
    position: GridPosition
    title: str | None


def laid_out(store: PanelStore, company: str) -> CompanyLayout:
    template = store.template_of(company)
    overrides = {each.panel_id: each for each in store.overrides(company)}
    placed, hidden = [], []
    for stored in store.panels_of_template(template.id):
        override = overrides.get(stored.id, PanelOverride(company, stored.id, None, None, False))
        title = override.title or stored.description.get("title")
        if override.hidden:
            hidden.append({"id": stored.id, "key": stored.key, "title": title})
        else:
            placed.append(_Placed(stored, TEMPLATE, override.position or stored.position, title))
    placed += [_Placed(stored, COMPANY, stored.position, stored.description.get("title"))
               for stored in store.panels_of_company(company)]
    panels = [
        panel_answer(each.stored, origin=each.origin, position=position, title=each.title)
        for each, position in zip(placed, settled([each.position for each in placed]))
    ]
    panels.sort(key=lambda panel: (panel["position"]["y"], panel["position"]["x"]))
    return CompanyLayout(template, tuple(panels), tuple(hidden))


def panel_answer(stored: StoredPanel, *, origin: str, position: GridPosition, title: str | None) -> dict:
    try:
        description, broken = asdict(described_stored_panel(stored)), None
    except PanelRefused as refused:
        unread = {"series": [], "stacked": False, "table": None, "argument": None}
        description, broken = unread | stored.description, str(refused)
    return description | {
        "id": stored.id,
        "key": stored.key,
        "title": title,
        "position": asdict(position),
        "origin": origin,
        "hidden": False,
        "broken": broken,
    }
