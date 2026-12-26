from collections.abc import Callable, Iterator, Mapping, Sequence
from types import MappingProxyType

from solidus.panels.ports.facade import FigureName, PanelDescription, PanelRefused, SeriesSpec
from solidus.panels.usecases.basis import ANNUAL, basis_of
from solidus.panels.usecases.held_figures import HeldFigures
from solidus.panels.usecases.layouts import PlacedPanel
from solidus.panels.usecases.panel_rules import is_every_member, plain_label
from solidus.panels.usecases.validation import described_stored_panel

ABBREVIATIONS: Mapping[str, str] = MappingProxyType({
    "cost_of_revenue": "COGS",
    "research_development": "R&D",
    "selling_general_admin": "SG&A",
    "ppe_net": "PP&E",
    "depreciation_amortization": "D&A",
    "sbc": "SBC",
})

TablesData = Callable[[str, Sequence[str]], Mapping[str, dict]]


def panel_lines(page: Sequence[PlacedPanel], held: HeldFigures, tables_of: Callable[[Sequence[str]], Mapping[str, dict]],
                table_name: Callable[[PanelDescription], str | None]) -> list[dict]:
    """Every shown panel with its series and the rows of its table, named and without values."""
    described = [(placed, _described(placed)) for placed in page if not placed.hidden]
    names = {placed.stored.id: table_name(panel) for placed, panel in described if panel is not None}
    tables = tables_of([name for name in names.values() if name is not None])
    return [line for placed, panel in described
            for line in _lines_of(placed, panel, held, tables.get(names.get(placed.stored.id)))]


def _described(placed: PlacedPanel) -> PanelDescription | None:
    try:
        return described_stored_panel(placed.stored)
    except PanelRefused:
        return None


def _lines_of(placed: PlacedPanel, panel: PanelDescription | None, held: HeldFigures,
              table: Mapping | None) -> Iterator[dict]:
    title = str(placed.title or placed.stored.key)

    def line(kind: str, label: str, key: str | None, *, annual_only: bool, row: int | None = None,
             figure: FigureName | None = None) -> dict:
        return {"panel_id": placed.stored.id, "tab": placed.tab, "panel": title, "label": label, "kind": kind,
                "key": key, "row": row, "abbreviations": _abbreviations(figure, label), "annual_only": annual_only}

    is_annual = panel is not None and basis_of(panel, held) == ANNUAL
    yield line("panel", title, placed.stored.key, annual_only=is_annual)
    if panel is None:
        return
    series_labels = set()
    for spec in panel.series:
        annual_only = held.has(spec, "FY") and not held.has(spec, "Q")
        for key, figure, label in _series(spec, held):
            series_labels.add(label)
            yield line("series", label, key, annual_only=annual_only, figure=figure)
    for place, row in enumerate(table["rows"] if table else ()):
        label = row["cells"][0]["text"].strip()
        if label not in series_labels:
            figure = None if row["figure"] is None else FigureName(**row["figure"])
            yield line("row", label, None if figure is None else figure.name, annual_only=is_annual, row=place,
                       figure=figure)


def _series(spec: SeriesSpec, held: HeldFigures) -> Iterator[tuple[str, FigureName | None, str]]:
    members = held.members(spec.figure) if is_every_member(spec.figure) else []
    for member in members:
        name = member.name.partition("/")[2]
        yield f"{spec.key}/{name}", member, name
    if not members:
        known = None if spec.figure is None else held.label(spec.figure)
        yield spec.key, spec.figure, spec.label or known or plain_label(spec)


def _abbreviations(figure: FigureName | None, label: str) -> list[str]:
    if figure is None or figure.source not in ("line_item", "metric"):
        return []
    known = ABBREVIATIONS.get(figure.name, figure.name.removesuffix("_pct").replace("_", " "))
    return [] if known.casefold() in label.casefold() else [known]
