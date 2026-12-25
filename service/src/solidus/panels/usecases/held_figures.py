from collections.abc import Sequence
from functools import cached_property

from solidus.figure_addresses.ports.facade import FigureSource
from solidus.figure_addresses.usecases.facade import addresses
from solidus.panels.ports.facade import FigureName, SeriesSpec
from solidus.panels.usecases.panel_rules import EVERY_MEMBER, is_every_member


class HeldFigures:
    """Which figures a company has, per period type, read once and without their values."""

    def __init__(self, sources: Sequence[FigureSource], company: str) -> None:
        self._sources = sources
        self._company = company

    @cached_property
    def _labels(self) -> dict[tuple[str, str], dict[str, str]]:
        labels: dict[tuple[str, str], dict[str, str]] = {}
        for each in addresses(self._sources, self._company):
            by_period_type = labels.setdefault((each.address.source, each.address.name), {})
            by_period_type[each.address.period_type] = each.label
        return labels

    def label(self, figure: FigureName) -> str | None:
        return next(iter(self._labels.get((figure.source, figure.name), {}).values()), None)

    def members(self, figure: FigureName) -> list[FigureName]:
        prefix = figure.name.removesuffix(EVERY_MEMBER) + "/"
        return [FigureName(source, name) for source, name in self._labels
                if source == figure.source and name.startswith(prefix)]

    def has(self, spec: SeriesSpec, period_type: str) -> bool:
        """Whether every figure the series is drawn from exists with this period type."""
        figures = tuple(spec.inputs.values()) if spec.figure is None else (spec.figure,)
        return all(self._has_figure(figure, period_type) for figure in figures)

    def _has_figure(self, figure: FigureName, period_type: str) -> bool:
        if is_every_member(figure):
            return any(self._has_figure(member, period_type) for member in self.members(figure))
        return period_type in self._labels.get((figure.source, figure.name), {})
