import re
from collections import Counter, deque
from collections.abc import Mapping
from typing import get_args

from solidus.figures.formulas import Formula, FormulaError, Name, names, Negation, Operation, parse
from solidus.kernel.facade import (
    Better,
    NODE_UNITS,
    ProjectionNode,
    ProjectionTree,
    REQUIRED_NODES,
    RESERVED_NAMES,
)

NODE_NAME = re.compile(r"[a-z][a-z0-9_]*")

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


def _name_problems(node: ProjectionNode) -> list[str]:
    if not NODE_NAME.fullmatch(node.name):
        return [f"{node.name} is not a node name; "
                "use lower-case letters, digits and underscores, starting with a letter"]
    if node.name in RESERVED_NAMES:
        return [f"{node.name} is a name the service computes; choose another name"]
    return []


def _formula_problems(node: ProjectionNode, tree: ProjectionTree) -> list[str]:
    if node.formula is None:
        return []
    try:
        formula = parse(node.formula)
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
        return _same_year_names(parse(text))
    except FormulaError:
        return ()


def _same_year_names(formula: Formula) -> tuple[str, ...]:
    match formula:
        case Name(name):
            return (name,)
        case Negation(operand):
            return _same_year_names(operand)
        case Operation(_, left, right):
            return (*_same_year_names(left), *_same_year_names(right))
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
