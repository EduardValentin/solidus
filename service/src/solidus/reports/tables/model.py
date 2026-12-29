from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal

from solidus.reports.tables.previews import preview_rows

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
class RowFigure:
    source: str
    name: str


@dataclass(frozen=True)
class BuiltTable:
    name: str
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]
    notes: tuple[str, ...] = ()
    row_figures: tuple[RowFigure | None, ...] = ()
    row_concepts: tuple[str, ...] = ()

    @property
    def figures(self) -> tuple[Figure, ...]:
        return tuple(cell.figure for row in self.rows for cell in row if cell.figure is not None)

    @property
    def row_names(self) -> tuple[str | None, ...]:
        figures = self.row_figures or (None,) * len(self.rows)
        return self.row_concepts or tuple(figure and figure.name for figure in figures)


def _signed(rounded: str) -> str:
    return rounded[1:] if rounded.startswith("-") and not any(c in "123456789" for c in rounded) else rounded


def _rounded(value: float, places: int, scale: int = 1) -> Decimal:
    return (Decimal(str(value)) / scale).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


_FORMATS = {
    "USD": lambda v: f"{_rounded(v, 0, MILLION):,}",
    "shares": lambda v: f"{_rounded(v, 1, MILLION):,}",
    "USD per share": lambda v: f"{_rounded(v, 2):,}",
    "percent": lambda v: f"{_rounded(v, 1):,}%",
    "ratio": lambda v: f"{_rounded(v, 2):,}",
    "days": lambda v: f"{_rounded(v, 0):,}".replace(",", ""),
    "count": lambda v: f"{_rounded(v, 0):,}",
    "index": lambda v: f"{_rounded(v, 1):,}",
}


def _plain(value: float) -> str:
    return f"{Decimal(str(value)).normalize():,f}"


def figure_text(value: float | None, unit: str, status: str = "resolved") -> str:
    if value is None:
        if status == "not_disclosed":
            return "not separately disclosed"
        return NOT_REPORTED_TEXT if status == "not_reported" else UNRESOLVED_TEXT
    return _signed(_FORMATS.get(unit, _plain)(value))


def figure_cell(value: float | None, unit: str, status: str = "resolved") -> Cell:
    return Cell(figure_text(value, unit, status), None if value is None else Figure(value, unit))


def _cell_data(cell: Cell) -> dict:
    figure = cell.figure
    return {"text": cell.text, "value": figure.value if figure else None, "unit": figure.unit if figure else None}


def table_data(table: BuiltTable) -> dict:
    row_figures = table.row_figures or (None,) * len(table.rows)
    return {
        "name": table.name,
        "title": table.title,
        "columns": list(table.columns),
        "rows": [
            {"figure": None if figure is None else asdict(figure), "cells": [_cell_data(cell) for cell in row]}
            for figure, row in zip(row_figures, table.rows, strict=True)
        ],
        "preview_rows": preview_rows(table.name, table.row_names),
        "notes": list(table.notes),
    }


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
