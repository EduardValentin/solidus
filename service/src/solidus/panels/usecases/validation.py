import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import asdict, fields
from typing import get_args

from solidus.figure_addresses.ports.facade import FigureSource
from solidus.figure_addresses.usecases.facade import addresses
from solidus.figures.facade import FormulaError, names, parse
from solidus.kernel.facade import (
    BREAKDOWN_NAMES,
    FigureSourceName,
    METRIC_NAMES,
    METRIC_UNITS,
    PERIOD_TYPES,
    QUARTER_TABLE,
    REGISTRY,
)
from solidus.panels.ports.facade import (
    FigureName,
    GridPosition,
    PanelDescription,
    PanelRefused,
    SeriesSpec,
    StoredPanel,
)
from solidus.panels.usecases.grid import GRID_COLUMNS
from solidus.panels.usecases.panel_rules import (
    ASSUMPTION_ACTUAL,
    AXES,
    BAR,
    BAR_LINE,
    BUILT_TABLE,
    EVERY_MEMBER,
    LATEST,
    PANEL_RULES,
    PANEL_TABLES,
    ROLES,
    SHARE_OF_TOTAL,
    TRANSFORM_UNITS,
    unit_after,
)
from solidus.reports.tables.facade import UNITS

_KEY = re.compile(r"[a-z][a-z0-9_]*")
_QUARTER = re.compile(r"FY\d{4}Q[1-4]", re.ASCII)
_LONGEST_TITLE = 80
_LOWEST_ROW = 10_000
_SOURCE_NAMES = get_args(FigureSourceName)
_PANEL_FIELDS = tuple(field.name for field in fields(PanelDescription))
_SERIES_FIELDS = tuple(field.name for field in fields(SeriesSpec))
_ADDED_WHEN_RETURNED = ("id", "origin", "hidden", "broken")
_SERIES_SHAPE = "series must be a list, each with a key and a figure or a formula"
_POSITION = (
    "the position needs whole numbers with x and y of 0 or more, w and h of 1 or more, "
    f"and x + w of at most {GRID_COLUMNS}"
)

Units = Mapping[FigureName, str]


def described_panel(payload: Mapping[str, object]) -> PanelDescription:
    reader = _PayloadReader()
    panel = reader.panel(payload)
    return _accepted(panel, [*reader.reasons, *_unit_reasons(panel, {})])


def described_stored_panel(stored: StoredPanel) -> PanelDescription:
    return described_panel({**stored.description, "key": stored.key, "position": asdict(stored.position)})


def described_template_panel(payload: Mapping[str, object]) -> PanelDescription:
    reader = _PayloadReader()
    panel = reader.panel(payload)
    shared_reasons = [
        f"series {series.key}: a template panel may name a line item, a metric or every member of a breakdown "
        f"such as segments/*, and {figure.source} {figure.name} is none of these"
        for series, figure in _named_figures(panel)
        if not _every_company_may_have(figure)
    ]
    return _accepted(panel, [*reader.reasons, *_row_reasons(panel), *shared_reasons, *_unit_reasons(panel, {})])


def described_company_panel(payload: Mapping[str, object], company: str,
                            sources: Sequence[FigureSource]) -> PanelDescription:
    reader = _PayloadReader()
    panel = reader.panel(payload)
    named = list(_named_figures(panel))
    stored = addresses(sources, company) if named else []
    held = {(each.address.source, each.address.name, each.address.period_type) for each in stored}
    unknown_reasons = [
        _unknown_figure(series, figure, company)
        for series, figure in named
        if not _is_held(figure, series.period_type, held)
    ]
    units = {FigureName(each.address.source, each.address.name): each.unit for each in stored}
    return _accepted(panel, [*reader.reasons, *_row_reasons(panel), *unknown_reasons, *_unit_reasons(panel, units)])


def _accepted(panel: PanelDescription, reasons: Sequence[str]) -> PanelDescription:
    if reasons:
        raise PanelRefused(reasons)
    return panel


def _row_reasons(panel: PanelDescription) -> list[str]:
    if panel.position is None or max(panel.position.y, panel.position.h) <= _LOWEST_ROW:
        return []
    return [f"the position needs y and h of at most {_LOWEST_ROW}"]


def is_every_member(figure: FigureName | None) -> bool:
    return figure is not None and figure.source == "breakdown" and figure.name.endswith(EVERY_MEMBER)


def _named_figures(panel: PanelDescription) -> Iterator[tuple[SeriesSpec, FigureName]]:
    for series in panel.series:
        if series.figure is not None:
            yield series, series.figure
        yield from ((series, figure) for figure in series.inputs.values())


def _every_company_may_have(figure: FigureName) -> bool:
    match figure.source:
        case "line_item":
            return figure.name in REGISTRY
        case "metric":
            return figure.name in METRIC_NAMES
        case "breakdown":
            return figure.name in {f"{breakdown}{EVERY_MEMBER}" for breakdown in BREAKDOWN_NAMES}
    return False


def _is_held(figure: FigureName, period_type: str | None, held: Collection[tuple[str, str, str]]) -> bool:
    return any(
        source == figure.source
        and (name.startswith(figure.name.removesuffix("*")) if is_every_member(figure) else name == figure.name)
        and period_type in (None, held_period_type)
        for source, name, held_period_type in held
    )


def _unknown_figure(series: SeriesSpec, figure: FigureName, company: str) -> str:
    pinned = "" if series.period_type is None else f" with period type {series.period_type}"
    return f"series {series.key}: {company} has no {figure.source} figure named {figure.name}{pinned}"


def _unit_reasons(panel: PanelDescription, stored_units: Units) -> list[str]:
    rule = PANEL_RULES.get(panel.type)
    if rule is None or rule.most_units is None:
        return []
    if panel.type != BAR_LINE:
        units = _units_of(panel.series, stored_units)
        return [_too_many_units(panel.type, units)] if len(units) > rule.most_units else []
    crowded = []
    for axis in AXES:
        units = _units_of([each for each in panel.series if each.axis == axis], stored_units)
        if len(units) > rule.most_units:
            crowded.append(f"{', '.join(units)} on axis {axis}")
    return [_too_many_units(panel.type, [" and ".join(crowded)])] if crowded else []


def _too_many_units(panel_type: str, units: Sequence[str]) -> str:
    return (f"{_a(panel_type)} panel draws {PANEL_RULES[panel_type].units_drawn} "
            f"and these series have {', '.join(units)}")


def _units_of(of_series: Sequence[SeriesSpec], stored_units: Units) -> list[str]:
    units = (unit_after(each.transform, _own_unit(each, stored_units)) for each in of_series)
    return list(dict.fromkeys(unit for unit in units if unit))


def _own_unit(series: SeriesSpec, stored_units: Units) -> str | None:
    figure = series.figure
    if figure is None:
        return series.unit
    if figure in stored_units:
        return stored_units[figure]
    match figure.source:
        case "line_item":
            return REGISTRY[figure.name].unit if figure.name in REGISTRY else None
        case "metric":
            return METRIC_UNITS.get(figure.name)
        case "breakdown":
            return "USD"
    return None


def _a(panel_type: str) -> str:
    return f"an {panel_type}" if panel_type == ASSUMPTION_ACTUAL else f"a {panel_type}"


def _is_one_of(value: object, allowed: Collection[str]) -> bool:
    return isinstance(value, str) and value in allowed


def _shown(value: object) -> str:
    return "(missing)" if value in (None, "") else str(value)


def _can_be_stored(value: object) -> bool:
    if isinstance(value, str):
        return not any(character == "\0" or "\ud800" <= character <= "\udfff" for character in value)
    if isinstance(value, Mapping):
        return all(_can_be_stored(each) for pair in value.items() for each in pair)
    if isinstance(value, Sequence):
        return all(_can_be_stored(each) for each in value)
    return True


def _given(payload: Mapping[str, object]) -> dict[str, object]:
    return {name: value for name, value in payload.items() if value is not None}


class _PayloadReader:
    def __init__(self) -> None:
        self.reasons: list[str] = []

    def panel(self, payload: Mapping[str, object]) -> PanelDescription:
        if not _can_be_stored(payload):
            raise PanelRefused(["a panel's text may not hold a NUL character or an unpaired surrogate; send plain text"])
        given = _given(payload)
        self._refuse_unknown_fields("panel", given, _PANEL_FIELDS, ignored=_ADDED_WHEN_RETURNED)
        panel_type = self._type(given.get("type"))
        key = self._key(given.get("key"))
        title = self._title(given.get("title"))
        series = self._all_series(given.get("series", []), panel_type)
        stacked = self._stacked(given.get("stacked", False), panel_type)
        table, argument = self._table(given.get("table"), given.get("argument"), panel_type)
        position = self._position(given.get("position"))
        return PanelDescription(key, panel_type, title, position, series, stacked, table, argument)

    def _refuse(self, reason: str) -> None:
        self.reasons.append(reason)

    def _refuse_unknown_fields(self, owner: str, given: Mapping[str, object], known: Sequence[str],
                               ignored: Sequence[str] = (), prefix: str = "") -> None:
        for name in given:
            if name not in known and name not in ignored:
                self._refuse(f"{prefix}{name} is not a field of a {owner}; use one of {', '.join(known)}")

    def _type(self, value: object) -> str:
        if _is_one_of(value, PANEL_RULES):
            return value
        self._refuse(f"{_shown(value)} is not a panel type; use one of {', '.join(PANEL_RULES)}")
        return ""

    def _key(self, value: object) -> str:
        if isinstance(value, str) and _KEY.fullmatch(value):
            return value
        self._refuse(f"the key {_shown(value)} must be lower-case letters, digits and underscores, "
                     "starting with a letter, such as revenue_growth")
        return ""

    def _title(self, value: object) -> str:
        if isinstance(value, str) and value.strip() and len(value) <= _LONGEST_TITLE:
            return value
        self._refuse(f"the title must have 1 to {_LONGEST_TITLE} characters")
        return ""

    def _stacked(self, value: object, panel_type: str) -> bool:
        if not isinstance(value, bool):
            self._refuse("stacked must be true or false")
            return False
        if value and panel_type not in ("", BAR):
            self._refuse("only a bar panel can be stacked")
        return value

    def _table(self, table: object, argument: object, panel_type: str) -> tuple[str | None, str | None]:
        if panel_type not in ("", BUILT_TABLE):
            if table is not None or argument is not None:
                self._refuse("only a built_table panel takes table and argument")
            return None, None
        if table is None and not panel_type:
            return None, None
        if not _is_one_of(table, PANEL_TABLES):
            self._refuse(f"{_shown(table)} is not a table a panel can show; use one of {', '.join(PANEL_TABLES)}")
            return None, None
        return table, self._argument(table, argument)

    def _argument(self, table: str, argument: object) -> str | None:
        if table != QUARTER_TABLE:
            if argument is not None:
                self._refuse(f"{table} takes no argument")
            return None
        if isinstance(argument, str) and (argument == LATEST or _QUARTER.fullmatch(argument)):
            return argument
        self._refuse(f"{QUARTER_TABLE} needs argument: {LATEST}, or a quarter such as FY2026Q2")
        return None

    def _position(self, value: object) -> GridPosition | None:
        if value is None:
            return None
        if isinstance(value, Mapping) and set(value) == {"x", "y", "w", "h"}:
            position = GridPosition(**value)
            whole = all(type(each) is int for each in value.values())
            if (whole and min(position.x, position.y) >= 0 and min(position.w, position.h) >= 1
                    and position.x + position.w <= GRID_COLUMNS):
                return position
        self._refuse(_POSITION)
        return None

    def _all_series(self, value: object, panel_type: str) -> tuple[SeriesSpec, ...]:
        if not isinstance(value, Sequence) or isinstance(value, str):
            self._refuse(_SERIES_SHAPE)
            return ()
        if panel_type == BUILT_TABLE:
            if value:
                self._refuse("a built_table panel takes no series")
            return ()
        self._check_count(len(value), panel_type)
        if not all(isinstance(each, Mapping) for each in value):
            self._refuse(_SERIES_SHAPE)
            return ()
        every = tuple(self._series(_given(each), number, panel_type) for number, each in enumerate(value, 1))
        self._check_together(every, panel_type)
        return every

    def _check_count(self, count: int, panel_type: str) -> None:
        if panel_type not in PANEL_RULES:
            return
        least, most = PANEL_RULES[panel_type].least_series, PANEL_RULES[panel_type].most_series
        if not least <= count <= most:
            allowed = f"exactly {least}" if least == most else f"{least} to {most}"
            self._refuse(f"{_a(panel_type)} panel takes {allowed} series and this one has {count}")

    def _check_together(self, every: Sequence[SeriesSpec], panel_type: str) -> None:
        keys = [each.key for each in every]
        for key in dict.fromkeys(keys):
            if keys.count(key) > 1:
                self._refuse(f"the series key {key} is used more than once; give each series its own key")
        shares = [each for each in every if each.transform == SHARE_OF_TOTAL]
        if len(shares) == 1 and not is_every_member(shares[0].figure):
            self._refuse("share_of_total needs at least two series, or one series that names every member "
                         "of a breakdown")
        if panel_type == BAR_LINE and {each.axis for each in every if each.axis} != set(AXES):
            self._refuse("a bar_line panel needs at least one series with axis bar and one with axis line")
        if panel_type == ASSUMPTION_ACTUAL and {each.role for each in every} != set(ROLES):
            self._refuse("an assumption_actual panel needs one series with role assumed and one with role actual")

    def _series(self, given: Mapping[str, object], number: int, panel_type: str) -> SeriesSpec:
        name = given.get("key")
        if not (isinstance(name, str) and _KEY.fullmatch(name)):
            self._key(name)
            name = str(number)
        prefix = f"series {name}: "
        self._refuse_unknown_fields("series", given, _SERIES_FIELDS, prefix=prefix)
        label = self._label(given.get("label"), prefix)
        figure, formula, inputs, unit = self._drawn(given, label, prefix)
        return SeriesSpec(
            key=name, label=label, figure=figure, formula=formula, inputs=inputs, unit=unit,
            transform=self._choice(given.get("transform"), tuple(TRANSFORM_UNITS), "transform", prefix),
            period_type=self._choice(given.get("period_type"), PERIOD_TYPES, "period type", prefix),
            axis=self._axis(given.get("axis"), panel_type, prefix),
            role=self._role(given.get("role"), panel_type, prefix),
        )

    def _label(self, value: object, prefix: str) -> str | None:
        if value is None or isinstance(value, str):
            return value or None
        self._refuse(f"{prefix}the label must be text")
        return None

    def _drawn(self, given: Mapping[str, object], label: str | None, prefix: str,
               ) -> tuple[FigureName | None, str | None, Mapping[str, FigureName], str | None]:
        figure, formula, inputs, unit = (given.get(name) for name in ("figure", "formula", "inputs", "unit"))
        if (figure is None) == (formula is None) or bool(inputs) != (formula is not None):
            self._refuse(f"{prefix}give a figure, or a formula with its inputs, and not both")
            return None, None, {}, None
        if figure is not None:
            if unit is not None:
                self._refuse(f"{prefix}a figure has its own unit; leave unit out")
            return self._figure(figure, prefix), None, {}, None
        if label is None or not _is_one_of(unit, UNITS):
            self._refuse(f"{prefix}a formula needs a label and a unit; use one of {', '.join(UNITS)}")
            unit = None
        named_inputs = self._inputs(inputs, prefix)
        self._check_formula(formula, inputs, prefix)
        return None, formula, named_inputs, unit

    def _figure(self, value: object, prefix: str) -> FigureName | None:
        if not isinstance(value, Mapping) or set(value) != {"source", "name"} or not isinstance(value["name"], str):
            self._refuse(f"{prefix}a figure has a source and a name, such as line_item and revenue")
            return None
        if not _is_one_of(value["source"], _SOURCE_NAMES):
            self._refuse(f"{prefix}{_shown(value['source'])} is not a figure source; "
                         f"use one of {', '.join(_SOURCE_NAMES)}")
            return None
        return FigureName(value["source"], value["name"])

    def _inputs(self, value: object, prefix: str) -> dict[str, FigureName]:
        if not isinstance(value, Mapping):
            self._refuse(f"{prefix}inputs must give a figure for each name in the formula")
            return {}
        found = {}
        for name, each in value.items():
            figure = self._figure(each, prefix)
            if is_every_member(figure):
                self._refuse(f"{prefix}a formula input names one member of a breakdown, "
                             f"such as segments/North America, not {figure.name}")
            elif figure is not None:
                found[name] = figure
        return found

    def _check_formula(self, formula: object, inputs: object, prefix: str) -> None:
        if not isinstance(formula, str):
            self._refuse(f"{prefix}the formula is not valid: it must be text")
            return
        try:
            used = names(parse(formula))
        except FormulaError as error:
            self._refuse(f"{prefix}the formula is not valid: {error}")
        except RecursionError:
            self._refuse(f"{prefix}the formula is not valid: it is nested too deeply")
        else:
            for name in used:
                if isinstance(inputs, Mapping) and name not in inputs:
                    self._refuse(f"{prefix}the formula names {name}, which inputs does not hold")

    def _choice(self, value: object, allowed: Sequence[str], kind: str, prefix: str) -> str | None:
        if value is None or _is_one_of(value, allowed):
            return value
        self._refuse(f"{prefix}{_shown(value)} is not a {kind}; use one of {', '.join(allowed)}, or leave it out")
        return None

    def _axis(self, value: object, panel_type: str, prefix: str) -> str | None:
        if panel_type == BAR_LINE:
            if _is_one_of(value, AXES):
                return value
            self._refuse(f"{prefix}a bar_line series needs axis bar or line")
        elif panel_type and value is not None:
            self._refuse(f"{prefix}only a bar_line series takes axis")
        return None

    def _role(self, value: object, panel_type: str, prefix: str) -> str | None:
        if panel_type == ASSUMPTION_ACTUAL:
            return value if _is_one_of(value, ROLES) else None
        if panel_type and value is not None:
            self._refuse(f"{prefix}only an assumption_actual series takes role assumed or actual")
        return None
