from solidus.explanations.ports.facade import Entry, EntryKind
from solidus.explanations.usecases.line_item_entries import LINE_ITEM_ENTRIES

_ENTRIES: dict[EntryKind, dict[str, Entry]] = {
    "line_item": LINE_ITEM_ENTRIES,
}


def entry(kind: EntryKind, key: str) -> Entry | None:
    return entries(kind).get(key)


def entries(kind: EntryKind) -> dict[str, Entry]:
    return dict(_ENTRIES.get(kind, {}))
