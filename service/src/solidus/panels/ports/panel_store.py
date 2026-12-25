from dataclasses import dataclass
from typing import Protocol

from solidus.panels.ports.descriptions import GridPosition, PanelDescription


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
    position: GridPosition
    description: dict


@dataclass(frozen=True)
class PanelOverride:
    company: str
    panel_id: int
    position: GridPosition | None
    title: str | None
    hidden: bool


class PanelStore(Protocol):
    def default_template(self) -> LayoutTemplate: ...

    def template_named(self, name: str) -> LayoutTemplate | None: ...

    def template_of(self, company: str) -> LayoutTemplate: ...

    def panels_of_template(self, template_id: int) -> list[StoredPanel]: ...

    def panels_of_company(self, company: str) -> list[StoredPanel]: ...

    def panel(self, panel_id: int) -> StoredPanel | None: ...

    def overrides(self, company: str) -> list[PanelOverride]: ...

    def save_company_panel(self, company: str, panel: PanelDescription) -> StoredPanel: ...

    def save_template_panel(self, template_id: int, panel: PanelDescription) -> StoredPanel: ...

    def replace_panel(self, panel_id: int, panel: PanelDescription) -> StoredPanel: ...

    def delete_panel(self, panel_id: int) -> None: ...

    def seeded_keys(self) -> set[str]: ...

    def mark_seeded(self, key: str) -> None: ...
