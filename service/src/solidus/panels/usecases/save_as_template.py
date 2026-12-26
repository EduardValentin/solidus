from dataclasses import dataclass, replace

from solidus.panels.ports.facade import LayoutTemplate, PanelDescription, PanelRefused, PanelStore
from solidus.panels.usecases.layouts import in_order, panels_on_page, PlacedPanel
from solidus.panels.usecases.templates import NAME_REASON, name_taken_reason, trimmed_name
from solidus.panels.usecases.validation import described_stored_panel, every_company_may_have, named_figures


@dataclass(frozen=True)
class NotCopied:
    key: str
    title: str | None
    reason: str


@dataclass(frozen=True)
class SavedTemplate:
    template: LayoutTemplate
    not_copied: tuple[NotCopied, ...]


def save_as_template(store: PanelStore, company: str, name: object) -> SavedTemplate:
    """A new template holding the company's page as it is shown; the company keeps the template it follows."""
    trimmed = trimmed_name(name)
    if trimmed is None:
        raise PanelRefused([NAME_REASON])
    if store.template_named(trimmed) is not None:
        raise PanelRefused([name_taken_reason(trimmed)])
    copied, not_copied = _copies(store, company)
    template = store.create_template(trimmed)
    for place, panel in enumerate(copied, 1):
        store.save_template_panel(template.id, panel, place)
    return SavedTemplate(template, tuple(not_copied))


def _copies(store: PanelStore, company: str) -> tuple[list[PanelDescription], list[NotCopied]]:
    copied, not_copied, keys = [], [], set()
    for each in in_order(panels_on_page(store, company, store.template_of(company))):
        if each.hidden:
            continue
        try:
            panel = _as_shared(each, company)
        except PanelRefused as refused:
            not_copied.append(NotCopied(each.stored.key, each.title, str(refused)))
            continue
        key = _free_key(panel.key, keys)
        keys.add(key)
        copied.append(replace(panel, key=key))
    return copied, not_copied


def _as_shared(placed: PlacedPanel, company: str) -> PanelDescription:
    """The panel as a template holds it, refused when it is broken or shows what only this company has."""
    panel = described_stored_panel(placed.stored)
    for _, figure in named_figures(panel):
        if not every_company_may_have(figure):
            raise PanelRefused([f"{placed.title} shows {figure.source} {figure.name}, which only {company} has"])
    return replace(panel, title=placed.title, level=placed.level, tab=placed.tab)


def _free_key(key: str, taken: set[str]) -> str:
    free, suffix = key, 1
    while free in taken:
        suffix += 1
        free = f"{key}_{suffix}"
    return free
