from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict

from solidus.panels.ports.facade import (
    LayoutTemplate,
    PanelDescription,
    PanelNotFound,
    PanelRefused,
    PanelStore,
    StoredPanel,
)
from solidus.panels.usecases.arranging import arranged_template
from solidus.panels.usecases.layouts import panel_answer
from solidus.panels.usecases.panel_rules import GRID_COLUMNS
from solidus.panels.usecases.standard_panels import STANDARD_TEMPLATE
from solidus.panels.usecases.validation import described_stored_panel

MOST_TEMPLATES = 200
LONGEST_NAME = 60
NAME_REASON = f"the name must have 1 to {LONGEST_NAME} characters"
STANDARD_REASON = (f"{STANDARD_TEMPLATE} is the service's own template and cannot be renamed or deleted; "
                   "copy it under another name instead")
NO_DEFAULT_REASON = ("a default layout template is needed; mark another template as the default "
                     "instead of unmarking this one")


def list_templates(store: PanelStore, loaded: Collection[str], *, limit: int, offset: int) -> dict:
    templates = store.templates()
    start = max(offset, 0)
    shown = templates[start:start + min(max(limit, 1), MOST_TEMPLATES)]
    return {
        "templates": [asdict(each) | {"panels": len(store.panels_of_template(each.id)),
                                      "companies": len(_companies_on(store, each, loaded))} for each in shown],
        "more": max(len(templates) - start - len(shown), 0),
    }


def show_template(store: PanelStore, loaded: Collection[str], template_id: int) -> dict:
    template = existing_template(store, template_id)
    return asdict(template) | {
        "companies": _companies_on(store, template, loaded),
        "grid": {"columns": GRID_COLUMNS},
        "panels": [panel_answer(each, None, level=each.level, tab=each.tab, title=each.description.get("title"))
                   for each in _in_order(store, template_id)],
    }


def create_template(store: PanelStore, name: object, copy_of: int | None) -> tuple[LayoutTemplate, bool]:
    """The template of that name, and whether this call created it."""
    trimmed = trimmed_name(name)
    reasons = [] if trimmed else [NAME_REASON]
    if trimmed and (existing := store.template_named(trimmed)) is not None:
        return existing, False
    copied = []
    if copy_of is not None:
        if reasons and store.template(copy_of) is None:
            raise PanelRefused([*reasons, _missing(copy_of)])
        existing_template(store, copy_of)
        copied, unreadable = _descriptions(_in_order(store, copy_of))
        reasons += unreadable
    if reasons:
        raise PanelRefused(reasons)
    created = store.create_template(trimmed)
    for place, panel in enumerate(copied, 1):
        store.save_template_panel(created.id, panel, place)
    return created, True


def update_template(store: PanelStore, template_id: int, *, name: object, is_default: bool | None,
                    order: Sequence[object] | None, entries: Sequence[Mapping[str, object]]) -> None:
    """Changes what is given, or nothing when any part is refused."""
    template = existing_template(store, template_id)
    reasons = [] if name is None else _rename_reasons(store, template, name)
    if is_default is False and template.is_default:
        reasons.append(NO_DEFAULT_REASON)
    changed, refused = arranged_template(store.panels_of_template(template_id), template.name,
                                         order=order, entries=entries)
    reasons += refused
    if reasons:
        raise PanelRefused(reasons)
    if name is not None and trimmed_name(name) != template.name:
        store.rename_template(template_id, trimmed_name(name))
    if is_default and not template.is_default:
        store.make_default(template_id)
    for each in changed:
        store.arrange_template_panel(each.id, place=each.place, level=each.level, tab=each.tab,
                                     title=each.description["title"])


def delete_template(store: PanelStore, template_id: int) -> list[str]:
    """The companies that follow the default again."""
    template = store.template(template_id)
    if template is None:
        return []
    reasons = [STANDARD_REASON] if template.name == STANDARD_TEMPLATE else []
    if template.is_default:
        reasons.append(f"{template.name} is the default layout template and cannot be deleted; "
                       "mark another template as the default first")
    if reasons:
        raise PanelRefused(reasons)
    returned = store.followers(template_id)
    store.delete_template(template_id)
    return returned


def choose_template(store: PanelStore, company: str, template_id: int) -> None:
    template = existing_template(store, template_id)
    store.follow_template(company, None if template.is_default else template_id)
    store.delete_overrides_outside(company, template_id)


def existing_template(store: PanelStore, template_id: int) -> LayoutTemplate:
    template = store.template(template_id)
    if template is None:
        raise PanelNotFound(_missing(template_id))
    return template


def _companies_on(store: PanelStore, template: LayoutTemplate, loaded: Collection[str]) -> list[str]:
    chosen = store.followers(template.id)
    if not template.is_default:
        return chosen
    with_a_choice = {company for each in store.templates() for company in store.followers(each.id)}
    return sorted({*chosen, *(set(loaded) - with_a_choice)})


def _rename_reasons(store: PanelStore, template: LayoutTemplate, name: object) -> list[str]:
    trimmed = trimmed_name(name)
    if trimmed == template.name:
        return []
    if template.name == STANDARD_TEMPLATE:
        return [STANDARD_REASON]
    if trimmed is None:
        return [NAME_REASON]
    if store.template_named(trimmed) is not None:
        return [name_taken_reason(trimmed)]
    return []


def name_taken_reason(name: str) -> str:
    return f"a layout template named {name} exists; choose another name"


def _in_order(store: PanelStore, template_id: int) -> list[StoredPanel]:
    return sorted(store.panels_of_template(template_id), key=lambda each: (each.place, each.id))


def _descriptions(panels: list[StoredPanel]) -> tuple[list[PanelDescription], list[str]]:
    described, reasons = [], []
    for each in panels:
        try:
            described.append(described_stored_panel(each))
        except PanelRefused as refused:
            reasons.append(f"panel {each.key} cannot be copied; replace it or remove it first: {refused}")
    return described, reasons


def trimmed_name(name: object) -> str | None:
    """The name without the spaces around it, or nothing when it is no name."""
    trimmed = name.strip() if isinstance(name, str) else ""
    return trimmed if 1 <= len(trimmed) <= LONGEST_NAME else None


def _missing(template_id: int) -> str:
    return f"no layout template {template_id}"
