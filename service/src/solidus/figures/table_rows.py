import re
from dataclasses import dataclass

CELL_DIVIDER = "|"


@dataclass(frozen=True)
class RowPosition:
    label: str
    cell_position: int


def row_position(passage: str, number_as_written: str) -> RowPosition | None:
    digits = number_as_written.strip("()-−")
    standalone = re.compile(rf"(?<![\d.,]){re.escape(digits)}(?!\d)(?![.,]\d)")
    for line in passage.splitlines():
        if CELL_DIVIDER not in line:
            continue
        label, *cells = line.split(CELL_DIVIDER)
        for position, cell in enumerate(cells, start=1):
            if standalone.search(cell):
                return RowPosition(" ".join(label.split()), position)
    return None
