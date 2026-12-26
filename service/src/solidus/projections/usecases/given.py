import math
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import get_args

from solidus.figures.facade import TRACKING_STATUSES
from solidus.kernel.facade import (
    FigureAddress,
    FigureSourceName,
    LENSES,
    NODE_UNITS,
    PERIOD_TYPES,
    PROJECTION_CASES,
    ProjectionNode,
)

NODE_KEYS = ("name", "label", "unit")
OPTIONAL_NODE_KEYS = ("formula", "reported", "better", "base_value")
ADDRESS_KEYS = ("source", "name", "period_type")
ENTRY_KEYS = ("node", "fiscal_year", "value")
MAXIMUM_LIMIT = 200
RATIONALE_WORDS = 300
BASIS_WORDS = 60
REPORTED_SOURCES = tuple(source for source in get_args(FigureSourceName) if source != "projection")

ValuesByYear = Mapping[str, Mapping[int, float]]


def case_problems(case: object) -> list[str]:
    if case in PROJECTION_CASES:
        return []
    return [f"{_shown(case)} is not a case; use one of {', '.join(PROJECTION_CASES)}"]


def list_problems(case: object, status: object, limit: int, offset: int) -> list[str]:
    problems = case_problems(case)
    if status is not None and status not in TRACKING_STATUSES:
        problems.append(f"{_shown(status)} is not a status; use one of {', '.join(TRACKING_STATUSES)}")
    if not 1 <= limit <= MAXIMUM_LIMIT:
        problems.append(f"limit must be from 1 to {MAXIMUM_LIMIT}")
    if offset < 0:
        problems.append("offset must be 0 or more")
    return problems


def reasoning_problems(lens: object, rationale: object, basis: object) -> list[str]:
    if lens is None and rationale is None and (basis is None or basis == {}):
        return ["give a lens, a rationale or a basis"]
    problems = [] if lens is None or lens in LENSES else [
        f"{_shown(lens)} is not a lens; use one of {', '.join(LENSES)}"]
    if rationale is not None:
        problems += _written_problems("the rationale", rationale, RATIONALE_WORDS)
    if basis is None:
        return problems
    if not isinstance(basis, dict):
        return [*problems, "basis is not an object; give one text for each assumption"]
    return problems + [problem for name, text in basis.items()
                       for problem in _written_problems(f"the basis of {_shown(name)}", text, BASIS_WORDS)]


def basis_problems(basis: object, assumptions: Sequence[str]) -> list[str]:
    if not isinstance(basis, dict):
        return []
    return [f"{_shown(name)} is not an assumption of the tree; a basis is written for an assumption"
            for name in basis if name not in assumptions]


def written_texts(rationale: object, basis: object) -> dict[str, str]:
    given = {"rationale": rationale}
    if isinstance(basis, dict):
        given.update({f"basis of {_shown(name)}": text for name, text in basis.items()})
    return {what: text for what, text in given.items() if _is_text(text)}


def _written_problems(what: str, text: object, limit: int) -> list[str]:
    if isinstance(text, str) and not text.strip():
        return [f"{what} is empty; write it or leave it out"]
    if not _is_text(text):
        return [f"{what} is not text"]
    words = len(text.split())
    return [] if words <= limit else [f"{what} has {words} words; write at most {limit}"]


def base_year_problems(base_fiscal_year: object) -> list[str]:
    sound = base_fiscal_year is None or _is_whole(base_fiscal_year)
    return [] if sound else ["base_fiscal_year is not a whole number"]


def node_problems(nodes: object) -> list[str]:
    if not isinstance(nodes, list):
        return ["nodes is not a list; give one object for each node"]
    return [problem for place, node in enumerate(nodes, start=1) for problem in _one_node_problems(node, place)]


def read_nodes(company: str, nodes: Sequence[Mapping]) -> tuple[ProjectionNode, ...]:
    return tuple(_read_node(company, _present(node)) for node in nodes)


def entry_problems(case: str, entries: object) -> list[str]:
    if not isinstance(entries, list):
        return [f"the values of the {case} case are not a list; give one entry for each value"]
    problems = [
        problem for place, entry in enumerate(entries, start=1)
        for problem in _one_entry_problems(entry, f"value {place} of the {case} case")
    ]
    if problems:
        return problems
    counts = Counter((entry["node"], entry["fiscal_year"]) for entry in entries)
    return [f"{node} is given more than once for FY{fiscal_year} in the {case} case; give one value"
            for (node, fiscal_year), count in counts.items() if count > 1]


def read_entries(entries: Sequence[Mapping]) -> ValuesByYear:
    values: dict[str, dict[int, float]] = {}
    for entry in entries:
        values.setdefault(entry["node"], {})[entry["fiscal_year"]] = float(entry["value"])
    return values


def values_problems(values: object) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, dict):
        return ["values is not an object; give a list of entries for each case"]
    return [problem for case, entries in values.items()
            for problem in case_problems(case) or entry_problems(case, entries)]


def read_values(values: Mapping[str, Sequence[Mapping]] | None) -> dict[str, ValuesByYear]:
    return {case: read_entries(entries) for case, entries in (values or {}).items()}


def _one_node_problems(node: object, place: int) -> list[str]:
    what = f"node {place}"
    if not isinstance(node, dict):
        return _key_problems(what, node, NODE_KEYS)
    given = _present(node)
    if _is_text(given.get("name")):
        what = given["name"]
    problems = _key_problems(what, node, NODE_KEYS, OPTIONAL_NODE_KEYS)
    problems += _text_problems(what, given, (*NODE_KEYS, "formula", "better"))
    if _is_text(given.get("unit")) and given["unit"] not in NODE_UNITS:
        problems.append(f"{what} has the unit {given['unit']}; use one of {', '.join(NODE_UNITS)}")
    if "reported" in given:
        problems += _address_problems(f"the reported figure of {what}", given["reported"])
    if "base_value" in given and not _is_finite(given["base_value"]):
        problems.append(f"the base_value of {what} is not a finite number")
    return problems


def _address_problems(what: str, address: object) -> list[str]:
    problems = _key_problems(what, address, ADDRESS_KEYS)
    if not isinstance(address, dict):
        return problems
    given = _present(address)
    problems += _text_problems(what, given, ADDRESS_KEYS)
    for key, accepted, listed in (
        ("source", get_args(FigureSourceName), REPORTED_SOURCES), ("period_type", PERIOD_TYPES, PERIOD_TYPES),
    ):
        if _is_text(given.get(key)) and given[key] not in accepted:
            problems.append(f"{what} has the {key} {given[key]}; use one of {', '.join(listed)}")
    return problems


def _one_entry_problems(entry: object, what: str) -> list[str]:
    problems = _key_problems(what, entry, ENTRY_KEYS)
    if not isinstance(entry, dict):
        return problems
    given = _present(entry)
    problems += _text_problems(what, given, ("node",))
    if "fiscal_year" in given and not _is_whole(given["fiscal_year"]):
        problems.append(f"the fiscal_year of {what} is not a whole number")
    if "value" in given and not _is_finite(given["value"]):
        problems.append(f"the value of {what} is not a finite number")
    return problems


def _key_problems(what: str, given: object, required: Sequence[str], optional: Sequence[str] = ()) -> list[str]:
    if not isinstance(given, dict):
        return [f"{what} is not an object; give it {', '.join(required)}"]
    known = (*required, *optional)
    missing = [f"{what} has no {key}" for key in required if given.get(key) is None]
    return missing + [f"{what} has the unknown key {_shown(key)}; use {', '.join(known)}"
                      for key in given if key not in known]


def _text_problems(what: str, given: Mapping, keys: Sequence[str]) -> list[str]:
    return [f"the {key} of {what} is not text" for key in keys if key in given and not _is_text(given[key])]


def _read_node(company: str, given: Mapping) -> ProjectionNode:
    address = given.get("reported")
    base_value = given.get("base_value")
    return ProjectionNode(
        name=given["name"],
        label=given["label"],
        unit=given["unit"],
        formula=given.get("formula"),
        reported=None if address is None else FigureAddress(company, **address),
        better=given.get("better", "higher"),
        base_value=None if base_value is None else float(base_value),
    )


def _present(given: Mapping) -> dict:
    return {key: value for key, value in given.items() if value is not None}


def _is_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != "" and "\x00" not in value and _shown(value) == value


def _shown(value: object) -> str:
    return str(value).encode("utf-8", "replace").decode("utf-8")


def _is_whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite(value: object) -> bool:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False
