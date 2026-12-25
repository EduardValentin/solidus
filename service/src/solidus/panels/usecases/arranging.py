from collections.abc import Mapping, Sequence
from dataclasses import replace

from solidus.panels.ports.facade import PanelOverride, PanelRefused, PanelStore, StoredPanel
from solidus.panels.usecases.panel_rules import LEVEL_REASON, LEVELS


def arrange(store: PanelStore, company: str, entries: Sequence[Mapping[str, object]]) -> None:
    """Stores the level of each named panel of a company's page, or nothing when any entry is refused."""
    page = {each.id: each for each in (*store.panels_of_template(store.template_of(company).id),
                                       *store.panels_of_company(company))}
    levels, reasons = {}, []
    named = set()
    for entry in entries:
        panel_id, level = entry.get("panel_id"), entry.get("level")
        number = panel_id if type(panel_id) is int else None
        if number in named:
            reasons.append(f"the same panel is named twice: {number}")
        elif number is not None:
            named.add(number)
        if number not in page:
            reasons.append(f"panel {panel_id} is not on {company}'s page")
        elif level not in LEVELS:
            reasons.append(f"panel {page[number].key}: {LEVEL_REASON}")
        else:
            levels[number] = level
    if reasons:
        raise PanelRefused(list(dict.fromkeys(reasons)))
    overrides = {each.panel_id: each for each in store.overrides(company)}
    for panel_id, level in levels.items():
        _save_level(store, company, page[panel_id], overrides.get(panel_id), level)


def _save_level(store: PanelStore, company: str, stored: StoredPanel, override: PanelOverride | None,
                level: str) -> None:
    if stored.company is not None:
        store.set_level(stored.id, level)
        return
    kept = override or PanelOverride(company, stored.id, None, None, None, False)
    store.save_override(replace(kept, level=level))
