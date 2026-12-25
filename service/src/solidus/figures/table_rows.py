import re
from dataclasses import dataclass

from solidus.figures.quoted_figures import DASHES, normalise
from solidus.kernel.facade import alternatives, CURRENCY_SYMBOLS, END_OF_TOKEN, MAGNITUDE, SCALE_TOKENS

CELL_DIVIDER = "|"
DOCUMENT_PLACEHOLDER = "<document>"
_MARK_OF_UNIT = {"percent": "a percent", "USD": "a currency amount", "USD per share": "a currency amount"}
_SCALE_CELL = re.compile(rf"(?:\((?:in )?)?(?:{alternatives(SCALE_TOKENS)}){END_OF_TOKEN}", re.IGNORECASE | re.ASCII)
_ONE_NUMBER = re.compile(rf"[-−]?(?:{MAGNITUDE})|\((?:{MAGNITUDE})\)")
_NOT_PART_OF_A_NUMBER = re.compile(rf"[\s%{re.escape(''.join(CURRENCY_SYMBOLS))}]")


@dataclass(frozen=True)
class RowPosition:
    label: str
    cell_position: int


@dataclass(frozen=True)
class RowReading:
    number_as_written: str
    passage: str


def row_position(passage: str, number_as_written: str) -> RowPosition | None:
    digits = number_as_written.strip("()-−")
    negative = number_as_written.startswith(("(", *DASHES))
    standalone = re.compile(rf"(?<![\d.,]){re.escape(digits)}(?!\d)(?![.,]\d)")
    for line in passage.splitlines():
        if CELL_DIVIDER not in line:
            continue
        label, *cells = line.split(CELL_DIVIDER)
        for position, cell in enumerate(cells, start=1):
            if _holds(cell, standalone, negative):
                return RowPosition(normalise(label), position)
    return None


def row_reading(text: str, label: str, cell_position: int, unit: str) -> RowReading | str:
    """A string is the reason nothing is read; DOCUMENT_PLACEHOLDER in it stands for the document's name."""
    wanted = normalise(label).casefold()
    rows = [line.strip() for line in text.splitlines()
            if CELL_DIVIDER in line and normalise(line.split(CELL_DIVIDER)[0]).casefold() == wanted]
    if not rows:
        return f'the row "{label}" was not found in {DOCUMENT_PLACEHOLDER}'
    if len(rows) > 1:
        return f'the row "{label}" appears {len(rows)} times in {DOCUMENT_PLACEHOLDER}'
    cells = rows[0].split(CELL_DIVIDER)[1:]
    number = _NOT_PART_OF_A_NUMBER.sub("", cells[cell_position - 1]) if 0 < cell_position <= len(cells) else ""
    if _ONE_NUMBER.fullmatch(number) is None:
        return f'the row "{label}" has no single number in cell {cell_position}'
    if mark := _mark_against_unit(cells, cell_position - 1, unit):
        return f'the row "{label}" has {mark} in cell {cell_position}, and the KPI\'s unit is {unit}'
    occurrences = len(re.findall(f"(?={re.escape(normalise(rows[0]))})", normalise(text)))
    if occurrences > 1:
        return f"the row occurs {occurrences} times in {DOCUMENT_PLACEHOLDER}"
    return RowReading(number, rows[0])


def _mark_against_unit(cells: list[str], index: int, unit: str) -> str | None:
    """A table often splits a number's sign or scale into the cell beside it."""
    cell = cells[index].strip()
    before = cells[index - 1].strip() if index > 0 else ""
    after = cells[index + 1].strip() if index + 1 < len(cells) else ""
    marks = {
        "a percent": "%" in cell or after.startswith("%"),
        "a currency amount": before.endswith(tuple(CURRENCY_SYMBOLS)) or any(sign in cell for sign in CURRENCY_SYMBOLS),
        "a scale": _SCALE_CELL.match(after) is not None,
    }
    fitting = _MARK_OF_UNIT.get(unit)
    return next((mark for mark, found in marks.items() if found and mark != fitting), None)


def _holds(cell: str, standalone: re.Pattern[str], negative: bool) -> bool:
    match = standalone.search(cell)
    if match is None or cell.count("(") != cell.count(")"):
        return False
    return _NOT_PART_OF_A_NUMBER.sub("", cell[:match.start()]).endswith(("(", *DASHES)) == negative
