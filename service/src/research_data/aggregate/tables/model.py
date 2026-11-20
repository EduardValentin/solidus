from dataclasses import dataclass

UNITS = ("USD", "shares", "USD per share", "percent", "ratio", "days", "count")
MILLION = 1_000_000
NOT_REPORTED_TEXT = "not reported"
UNRESOLVED_TEXT = "—"


@dataclass(frozen=True)
class Figure:
    value: float
    unit: str


@dataclass(frozen=True)
class Cell:
    text: str
    figure: Figure | None = None


@dataclass(frozen=True)
class BuiltTable:
    name: str
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]
    notes: tuple[str, ...] = ()

    @property
    def figures(self) -> tuple[Figure, ...]:
        return tuple(cell.figure for row in self.rows for cell in row if cell.figure is not None)


def _signed(rounded: str) -> str:
    return rounded[1:] if rounded.startswith("-") and not any(c in "123456789" for c in rounded) else rounded


_FORMATS = {
    "USD": lambda v: f"{v / MILLION:,.0f}",
    "shares": lambda v: f"{v / MILLION:,.1f}",
    "USD per share": lambda v: f"{v:,.2f}",
    "percent": lambda v: f"{v:,.1f}%",
    "ratio": lambda v: f"{v:,.2f}",
    "days": lambda v: f"{v:.0f}",
    "count": lambda v: f"{v:,.0f}",
}


def figure_cell(value: float | None, unit: str, status: str = "resolved") -> Cell:
    if value is None:
        return Cell(NOT_REPORTED_TEXT if status == "not_reported" else UNRESOLVED_TEXT)
    return Cell(_signed(_FORMATS[unit](value)), Figure(value, unit))


def _escaped(text: str) -> str:
    return text.replace("|", "\\|")


def _line(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def render(table: BuiltTable) -> str:
    separator = [":---"] + ["---:"] * (len(table.columns) - 1)
    lines = [
        f"**{table.title}**",
        "",
        _line([_escaped(c) for c in table.columns]),
        _line(separator),
        *(_line([_escaped(cell.text) for cell in row]) for row in table.rows),
    ]
    for note in table.notes:
        lines += ["", note]
    return "\n".join(lines) + "\n"
