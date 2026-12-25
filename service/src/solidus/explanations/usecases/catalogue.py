from solidus.explanations.ports.facade import Entry, EntryKind
from solidus.explanations.usecases.line_item_entries import LINE_ITEM_ENTRIES
from solidus.explanations.usecases.metric_entries import METRIC_ENTRIES
from solidus.explanations.usecases.term_entries import (
    BREAKDOWN_ENTRIES,
    JUDGMENT_LEVEL_ENTRIES,
    PANEL_TYPE_ENTRIES,
    SOURCE_ENTRIES,
    STATUS_ENTRIES,
)

_ENTRIES: dict[EntryKind, dict[str, Entry]] = {
    "line_item": LINE_ITEM_ENTRIES,
    "metric": METRIC_ENTRIES,
    "breakdown": BREAKDOWN_ENTRIES,
    "source": SOURCE_ENTRIES,
    "panel_type": PANEL_TYPE_ENTRIES,
    "judgment_level": JUDGMENT_LEVEL_ENTRIES,
    "status": STATUS_ENTRIES,
}


def entry(kind: EntryKind, key: str) -> Entry | None:
    return entries(kind).get(key)


def entries(kind: EntryKind) -> dict[str, Entry]:
    return dict(_ENTRIES.get(kind, {}))
