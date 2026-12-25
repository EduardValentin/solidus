from copy import deepcopy
from dataclasses import replace
from itertools import count

from solidus.panels.ports.facade import (
    description_fields,
    LayoutTemplate,
    Level,
    PanelDescription,
    PanelNotFound,
    PanelOverride,
    StoredPanel,
    Tab,
)


class InMemoryPanelStore:
    def __init__(self) -> None:
        self._template_ids = count(1)
        self._panel_ids = count(1)
        self._templates: dict[int, LayoutTemplate] = {}
        self._panels: dict[int, StoredPanel] = {}
        self._followed: dict[str, int] = {}
        self._overrides: dict[tuple[str, int], PanelOverride] = {}
        self._seeded: set[str] = set()
        self.add_template("Standard", is_default=True)

    def add_template(self, name: str, *, is_default: bool = False) -> LayoutTemplate:
        template = LayoutTemplate(next(self._template_ids), name, is_default)
        self._templates[template.id] = template
        return template

    def remove_template(self, template_id: int) -> None:
        for panel in self.panels_of_template(template_id):
            self.delete_panel(panel.id)
        del self._templates[template_id]

    def follow(self, company: str, template_id: int) -> None:
        self._followed[company] = template_id

    def put(self, panel: StoredPanel) -> None:
        if (panel.template_id is None) == (panel.company is None):
            raise ValueError("a panel belongs to exactly one template or company")
        self._panels[panel.id] = deepcopy(panel)

    def default_template(self) -> LayoutTemplate:
        return next(each for each in self._templates.values() if each.is_default)

    def template_named(self, name: str) -> LayoutTemplate | None:
        return next((each for each in self._templates.values() if each.name == name), None)

    def template_of(self, company: str) -> LayoutTemplate:
        followed = self._followed.get(company)
        return self.default_template() if followed is None else self._templates[followed]

    def panels_of_template(self, template_id: int) -> list[StoredPanel]:
        return self._owned_by(template_id, None)

    def panels_of_company(self, company: str) -> list[StoredPanel]:
        return self._owned_by(None, company)

    def panel(self, panel_id: int) -> StoredPanel | None:
        return deepcopy(self._panels.get(panel_id))

    def overrides(self, company: str) -> list[PanelOverride]:
        return [each for key, each in sorted(self._overrides.items()) if key[0] == company]

    def save_company_panel(self, company: str, panel: PanelDescription) -> StoredPanel:
        return self._save(None, company, panel, self._highest_place_on_the_page(company) + 1)

    def save_template_panel(self, template_id: int, panel: PanelDescription, place: int) -> StoredPanel:
        saved = self._save(template_id, None, panel, place)
        self._panels[saved.id] = replace(saved, place=place)
        return self.panel(saved.id)

    def replace_panel(self, panel_id: int, panel: PanelDescription) -> StoredPanel:
        if panel_id not in self._panels:
            raise PanelNotFound(f"no panel {panel_id}")
        stored = self._panels[panel_id]
        self._panels[panel_id] = replace(
            stored, level=panel.level or stored.level, tab=panel.tab or stored.tab,
            description=description_fields(panel))
        return self.panel(panel_id)

    def set_level(self, panel_id: int, level: Level) -> None:
        self._panels[panel_id] = replace(self._company_panel(panel_id), level=level)

    def set_tab(self, panel_id: int, tab: Tab) -> None:
        self._panels[panel_id] = replace(self._company_panel(panel_id), tab=tab)

    def place_panel(self, panel_id: int, place: int) -> None:
        self._panels[panel_id] = replace(self._company_panel(panel_id), place=place)

    def rename_panel(self, panel_id: int, title: str) -> None:
        stored = self._company_panel(panel_id)
        self._panels[panel_id] = replace(stored, description=stored.description | {"title": title})

    def save_override(self, override: PanelOverride) -> None:
        self._overrides[override.company, override.panel_id] = override

    def delete_override(self, company: str, panel_id: int) -> None:
        self._overrides.pop((company, panel_id), None)

    def delete_panel(self, panel_id: int) -> None:
        self._panels.pop(panel_id, None)
        self._overrides = {key: each for key, each in self._overrides.items() if key[1] != panel_id}

    def seeded_keys(self) -> set[str]:
        return set(self._seeded)

    def mark_seeded(self, key: str) -> None:
        self._seeded.add(key)

    def _company_panel(self, panel_id: int) -> StoredPanel:
        stored = self._panels.get(panel_id)
        if stored is None or stored.company is None:
            raise PanelNotFound(f"no company panel {panel_id}")
        return stored

    def _owned_by(self, template_id: int | None, company: str | None) -> list[StoredPanel]:
        return [deepcopy(each) for _, each in sorted(self._panels.items())
                if (each.template_id, each.company) == (template_id, company)]

    def _highest_place_on_the_page(self, company: str) -> int:
        panels = [*self.panels_of_template(self.template_of(company).id), *self.panels_of_company(company)]
        places = [each.place for each in (*panels, *self.overrides(company)) if each.place is not None]
        return max(places, default=0)

    def _save(self, template_id: int | None, company: str | None, panel: PanelDescription, place: int) -> StoredPanel:
        existing = next((each for each in self._owned_by(template_id, company) if each.key == panel.key), None)
        if existing is not None:
            return self.replace_panel(existing.id, panel)
        if panel.level is None or panel.tab is None:
            raise ValueError(f"the new panel {panel.key} needs a level and a tab")
        panel_id = next(self._panel_ids)
        self.put(StoredPanel(panel_id, template_id, company, panel.key, place, panel.level, panel.tab,
                             description_fields(panel)))
        return self.panel(panel_id)
