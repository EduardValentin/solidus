from dataclasses import dataclass
from typing import get_args, Literal

EntryKind = Literal["line_item", "metric", "breakdown", "source", "panel_type", "judgment_level", "status"]
ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind)


@dataclass(frozen=True)
class Entry:
    what: str
    why_it_matters: str | None
    watch_out: str | None = None
    formulas: tuple[str, ...] = ()
    label: str | None = None
