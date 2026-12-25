import math
import re
from collections import Counter, deque
from collections.abc import Mapping
from typing import get_args

from solidus.figures.formulas import (
    evaluate,
    Formula,
    FormulaError,
    Name,
    names,
    Negation,
    Operation,
    parse,
    Prior,
)
from solidus.kernel.facade import (
    Better,
    CaseValues,
    NODE_UNITS,
    PROJECTED_YEARS,
    ProjectedYear,
    PROJECTION_CASES,
    ProjectionNode,
    ProjectionRefused,
    ProjectionTree,
    REQUIRED_NODES,
    RESERVED_NAMES,
    TreeProjection,
)

NODE_NAME = re.compile(r"[a-z][a-z0-9_]*")
FORMULA_MARK = re.compile(r"[-+*/(]")
MAXIMUM_MARKS = 100
MARGINS = {
    "gross_margin_pct": "gross_profit",
    "operating_margin_pct": "operating_profit",
    "net_margin_pct": "net_income",
    "fcf_margin_pct": "free_cash_flow",
}
GROWTH_RATES = {"revenue_growth_pct": "revenue", "net_income_growth_pct": "net_income"}
MAXIMUM_MULTIPLE = 1000
MAXIMUM_DIVIDEND = 1000000
LARGEST_FIGURE = 1e15

Dependencies = Mapping[str, tuple[str, ...]]


def tree_problems(tree: ProjectionTree) -> list[str]:
    counts = Counter(node.name for node in tree.nodes)
    problems = [
        f"the tree has no node named {name}; add it as an assumption or with a formula"
        for name in REQUIRED_NODES if name not in counts
    ]
    problems += [
        f"{name} appears more than once; give each node its own name" for name, count in counts.items() if count > 1
    ]
    for node in tree.nodes:
        problems += [
            *_name_problems(node), *_formula_problems(node, tree), *_reported_problems(node, tree.company),
            *_choice_problems(node),
        ]
    problems += [
        f"these nodes depend on each other in a circle: {' → '.join(circle)}; make one of them an assumption"
        for circle in _circles(_same_year_dependencies(tree))
    ]
    return list(dict.fromkeys(problems))


def project_tree(tree: ProjectionTree, case: CaseValues, base: Mapping[str, float], price: float) -> TreeProjection:
    problems = tree_problems(tree)
    if problems:
        raise ProjectionRefused(problems)
    formulas = _formulas_in_dependency_order(tree)
    base_year = {name: float(value) for name, value in base.items() if _is_number(value)}
    case_problems = _case_problems(tree, case)
    years, gaps = _evaluated_years({} if case_problems else formulas, _assumptions_by_year(tree, case), base_year)
    projection = _projection(case.scenario, years, price)
    problems = [
        *case_problems, *_base_problems(formulas, base_year), *gaps, *_range_problems(years), *_price_problems(price),
        *_size_problems(projection),
    ]
    if problems:
        raise ProjectionRefused(problems)
    return projection


def _projected_years(tree: ProjectionTree) -> range:
    return range(tree.base_fiscal_year + 1, tree.base_fiscal_year + PROJECTED_YEARS + 1)


def _case_problems(tree: ProjectionTree, case: CaseValues) -> list[str]:
    problems = []
    if case.scenario not in PROJECTION_CASES:
        problems.append(f"{case.scenario} is not a case; use one of {', '.join(PROJECTION_CASES)}")
    for node in tree.nodes:
        if node.name not in case.values:
            if node.formula is None:
                problems.append(f"{node.name} has no values in the {case.scenario} case; give its five values")
        elif node.formula is None:
            problems += _value_problems(node.name, case.values[node.name], _projected_years(tree))
        else:
            problems.append(f"{node.name} is computed by a formula; set the assumptions it depends on instead")
    known = {node.name for node in tree.nodes}
    return problems + [f"{name} is not a node of the tree" for name in case.values if name not in known]


def _value_problems(name: str, values: tuple[float, ...], years: range) -> list[str]:
    problems = []
    if len(values) != len(years):
        problems.append(f"{name} has {len(values)} values; "
                        f"give exactly five, one for each year from FY{years[0]} to FY{years[-1]}")
    return problems + [
        f"{name} has a value that is not a number in FY{fiscal_year}"
        for fiscal_year, value in zip(years, values) if not _is_number(value)
    ]


def _base_problems(formulas: Mapping[str, Formula], base_year: Mapping[str, float]) -> list[str]:
    read = dict.fromkeys(name for formula in formulas.values() for name in _names_read(formula, Prior))
    return [
        f"prior({name}) needs the base year's value of {name}, and the base holds none; "
        f"link {name} to a reported figure or give it a base value"
        for name in read if name not in base_year
    ]


def _formulas_in_dependency_order(tree: ProjectionTree) -> dict[str, Formula]:
    waiting = {node.name: _parsed(node.formula) for node in tree.nodes if node.formula is not None}
    dependencies = _same_year_dependencies(tree)
    ordered: dict[str, Formula] = {}
    while waiting:
        ready = [name for name in waiting if not any(read in waiting for read in dependencies[name])]
        ordered |= {name: waiting.pop(name) for name in ready}
    return ordered


def _assumptions_by_year(tree: ProjectionTree, case: CaseValues) -> dict[int, dict[str, float]]:
    given = {node.name: case.values.get(node.name, ()) for node in tree.nodes if node.formula is None}
    return {
        fiscal_year: {
            name: float(values[place]) for name, values in given.items()
            if place < len(values) and _is_number(values[place])
        }
        for place, fiscal_year in enumerate(_projected_years(tree))
    }


def _evaluated_years(
    formulas: Mapping[str, Formula], assumptions: Mapping[int, Mapping[str, float]], base_year: Mapping[str, float],
) -> tuple[tuple[ProjectedYear, ...], list[str]]:
    years, gaps, before = [], [], base_year
    for fiscal_year, given in assumptions.items():
        figures: dict[str, float | None] = dict(given)
        for name, formula in formulas.items():
            figures[name] = evaluate(formula, _usable(figures), before)
        values = _usable(figures)
        gaps += [
            f"{name} has no value in FY{fiscal_year}: its formula divides by zero or reads a figure with no value"
            for name, formula in formulas.items()
            if figures[name] is None and _reads_only_known_figures(formula, values, before)
        ]
        years.append(ProjectedYear(fiscal_year, {**figures, **_derived_figures(values, before)}))
        before = values
    return tuple(years), gaps


def _usable(figures: Mapping[str, float | None]) -> dict[str, float]:
    return {name: value for name, value in figures.items() if value is not None and math.isfinite(value)}


def _derived_figures(values: Mapping[str, float], before: Mapping[str, float]) -> dict[str, float | None]:
    margins = {margin: _ratio(values.get(name), values.get("revenue")) for margin, name in MARGINS.items()}
    growth = {rate: _ratio(values.get(name), before.get(name)) for rate, name in GROWTH_RATES.items()}
    return {
        **{name: None if ratio is None else ratio * 100.0 for name, ratio in margins.items()},
        **{name: None if ratio is None else (ratio - 1) * 100.0 for name, ratio in growth.items()},
        "eps": _ratio(values.get("net_income"), values.get("diluted_shares")),
    }


def _ratio(figure: float | None, divisor: float | None) -> float | None:
    return None if figure is None or divisor is None or divisor == 0 else figure / divisor


def _projection(scenario: str, years: tuple[ProjectedYear, ...], price: float) -> TreeProjection:
    dividends = sum(_usable(year.figures).get("dividend_per_share", 0.0) for year in years)
    share_price = _share_price(_usable(years[-1].figures))
    has_return = share_price is not None and share_price + dividends >= 0 and not _price_problems(price)
    return TreeProjection(
        scenario=scenario,
        years=years,
        dividends_per_share_total=dividends,
        share_price=share_price,
        yearly_return_pct=_yearly_return_pct(share_price + dividends, price) if has_return else None,
    )


def _share_price(last_year: Mapping[str, float]) -> float | None:
    eps, multiple = last_year.get("eps"), last_year.get("exit_multiple")
    return None if eps is None or eps <= 0 or multiple is None else eps * multiple


def _yearly_return_pct(received: float, price: float) -> float:
    return ((received / price) ** (1 / PROJECTED_YEARS) - 1) * 100.0


def _range_problems(years: tuple[ProjectedYear, ...]) -> list[str]:
    multiple = years[-1].figures.get("exit_multiple")
    problems = [
        f"diluted_shares must be above zero in FY{year.fiscal_year}"
        for year in years if (shares := year.figures.get("diluted_shares")) is not None and shares <= 0
    ]
    if multiple is not None and not 0 < multiple <= MAXIMUM_MULTIPLE:
        problems.append(f"exit_multiple must be above 0 and at most {MAXIMUM_MULTIPLE} in FY{years[-1].fiscal_year}")
    return problems + [
        f"dividend_per_share must be between 0 and {MAXIMUM_DIVIDEND} in FY{year.fiscal_year}"
        for year in years
        if (dividend := year.figures.get("dividend_per_share")) is not None and not 0 <= dividend <= MAXIMUM_DIVIDEND
    ]


def _price_problems(price: float) -> list[str]:
    return [] if _is_number(price) and price > 0 else ["the price must be above zero"]


def _size_problems(projection: TreeProjection) -> list[str]:
    figures = [(name, year.fiscal_year, value) for year in projection.years for name, value in year.figures.items()]
    last = projection.years[-1].fiscal_year
    figures += [
        ("share_price", last, projection.share_price), ("yearly_return_pct", last, projection.yearly_return_pct),
    ]
    return [
        f"{name} is too large to show in FY{fiscal_year}; lower the values that drive it"
        for name, fiscal_year, value in figures if value is not None and not abs(value) < LARGEST_FIGURE
    ]


def _reads_only_known_figures(formula: Formula, values: Mapping[str, float], before: Mapping[str, float]) -> bool:
    return (all(name in values for name in _names_read(formula, Name))
            and all(name in before for name in _names_read(formula, Prior)))


def _is_number(value: object) -> bool:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _name_problems(node: ProjectionNode) -> list[str]:
    if not NODE_NAME.fullmatch(node.name):
        return [f"{node.name} is not a node name; "
                "use lower-case letters, digits and underscores, starting with a letter"]
    if node.name in RESERVED_NAMES:
        return [f"{node.name} is a name the service computes; choose another name"]
    return []


def _parsed(text: str) -> Formula:
    positions = [mark.start() + 1 for mark in FORMULA_MARK.finditer(text)]
    if len(positions) > MAXIMUM_MARKS:
        raise FormulaError(f"expected at most {MAXIMUM_MARKS} operators and opening parentheses, and found another",
                           positions[MAXIMUM_MARKS])
    return parse(text)


def _formula_problems(node: ProjectionNode, tree: ProjectionTree) -> list[str]:
    if node.formula is None:
        return []
    try:
        formula = _parsed(node.formula)
    except FormulaError as error:
        return [f"the formula of {node.name} does not parse: {error}"]
    known = {other.name for other in tree.nodes}
    return [
        f"the formula of {node.name} names {name}, which is not a node of the tree"
        for name in names(formula) if name not in known
    ]


def _reported_problems(node: ProjectionNode, company: str) -> list[str]:
    if node.reported is None:
        return []
    problems = []
    if node.reported.company != company:
        problems.append(f"{node.name} is tracked against a figure of {node.reported.company}; "
                        f"a node may name only a figure of {company}")
    if node.reported.source == "projection":
        problems.append(f"{node.name} is tracked against a projection figure; name a reported figure")
    return problems


def _choice_problems(node: ProjectionNode) -> list[str]:
    problems = []
    if node.unit not in NODE_UNITS:
        problems.append(f"{node.name} has the unit {node.unit}; use one of {', '.join(NODE_UNITS)}")
    if node.better not in get_args(Better):
        problems.append(f"{node.name} says better is {node.better}; use higher or lower")
    return problems


def _same_year_dependencies(tree: ProjectionTree) -> Dependencies:
    dependencies: dict[str, tuple[str, ...]] = {node.name: () for node in tree.nodes}
    for node in tree.nodes:
        dependencies[node.name] += _names_read_this_year(node.formula)
    return dependencies


def _names_read_this_year(text: str | None) -> tuple[str, ...]:
    if text is None:
        return ()
    try:
        return _names_read(_parsed(text), Name)
    except FormulaError:
        return ()


def _names_read(formula: Formula, kind: type[Name] | type[Prior]) -> tuple[str, ...]:
    match formula:
        case Name(name) | Prior(name):
            return (name,) if isinstance(formula, kind) else ()
        case Negation(operand):
            return _names_read(operand, kind)
        case Operation(_, left, right):
            return (*_names_read(left, kind), *_names_read(right, kind))
    return ()


def _circles(dependencies: Dependencies) -> list[tuple[str, ...]]:
    position = {name: place for place, name in enumerate(dependencies)}
    circles = []
    for name, read in dependencies.items():
        for other in read:
            path = _shortest_path(dependencies, other, name)
            if path:
                first = path.index(min(path, key=position.__getitem__))
                circles.append((*path[first:], *path[:first], path[first]))
    return list(dict.fromkeys(circles))


def _shortest_path(dependencies: Dependencies, start: str, end: str) -> tuple[str, ...]:
    paths = deque([(start,)])
    seen = {start}
    while paths:
        path = paths.popleft()
        if path[-1] == end:
            return path
        for name in dependencies.get(path[-1], ()):
            if name not in seen:
                seen.add(name)
                paths.append((*path, name))
    return ()
