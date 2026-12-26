from dataclasses import dataclass
from typing import Protocol

from solidus.panels.ports.descriptions import Level, PanelDescription, Tab


@dataclass(frozen=True)
class LayoutTemplate:
    id: int
    name: str
    is_default: bool


@dataclass(frozen=True)
class StoredPanel:
    id: int
    template_id: int | None
    company: str | None
    key: str
    place: int
    level: Level
    tab: Tab
    description: dict


@dataclass(frozen=True)
class PanelOverride:
    company: str
    panel_id: int
    place: int | None = None
    level: Level | None = None
    title: str | None = None
    hidden: bool = False
    tab: Tab | None = None


class PanelStore(Protocol):
    def default_template(self) -> LayoutTemplate: ...

    def templates(self) -> list[LayoutTemplate]: ...

    def template(self, template_id: int) -> LayoutTemplate | None: ...

    def template_named(self, name: str) -> LayoutTemplate | None: ...

    def template_of(self, company: str) -> LayoutTemplate: ...

    def create_template(self, name: str) -> LayoutTemplate: ...

    def rename_template(self, template_id: int, name: str) -> None: ...

    def make_default(self, template_id: int) -> None: ...

    def delete_template(self, template_id: int) -> None: ...

    def follow_template(self, company: str, template_id: int | None) -> None:
        """Without a template, the company follows whichever is the default."""

    def followers(self, template_id: int) -> list[str]:
        """The companies the template was chosen for; those that follow it only as the default are not named."""

    def panels_of_template(self, template_id: int) -> list[StoredPanel]: ...

    def panels_of_company(self, company: str) -> list[StoredPanel]: ...

    def panel(self, panel_id: int) -> StoredPanel | None: ...

    def overrides(self, company: str) -> list[PanelOverride]: ...

    def save_company_panel(self, company: str, panel: PanelDescription) -> StoredPanel: ...

    def save_template_panel(self, template_id: int, panel: PanelDescription, place: int) -> StoredPanel: ...

    def replace_panel(self, panel_id: int, panel: PanelDescription) -> StoredPanel: ...

    def set_level(self, panel_id: int, level: Level) -> None: ...

    def set_tab(self, panel_id: int, tab: Tab) -> None: ...

    def place_panel(self, panel_id: int, place: int) -> None: ...

    def rename_panel(self, panel_id: int, title: str) -> None: ...

    def arrange_template_panel(self, panel_id: int, *, place: int, level: Level, tab: Tab, title: str) -> None: ...

    def save_override(self, override: PanelOverride) -> None: ...

    def delete_override(self, company: str, panel_id: int) -> None: ...

    def delete_overrides_outside(self, company: str, template_id: int) -> None: ...

    def delete_panel(self, panel_id: int) -> None: ...

    def seeded_keys(self) -> set[str]: ...

    def mark_seeded(self, key: str) -> None: ...
