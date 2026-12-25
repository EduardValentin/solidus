from solidus.explanations.ports.facade import Entry, EntryKind

_ENTRIES: dict[EntryKind, dict[str, Entry]] = {}


def entry(kind: EntryKind, key: str) -> Entry | None:
    return entries(kind).get(key)


def entries(kind: EntryKind) -> dict[str, Entry]:
    return dict(_ENTRIES.get(kind, {}))
