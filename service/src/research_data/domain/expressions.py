import re
from collections.abc import Mapping
from dataclasses import dataclass

_TERM = re.compile(r"\s*([+-])?\s*([a-z][a-z0-9-]*:[A-Za-z0-9]+)\s*")


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True)
class Term:
    sign: int
    concept: str


def parse(text: str) -> tuple[Term, ...]:
    terms: list[Term] = []
    position = 0
    while position < len(text):
        match = _TERM.match(text, position)
        if match is None or (terms and match.group(1) is None):
            raise ExpressionError(f"not a signed sum of concepts: {text!r}")
        terms.append(Term(-1 if match.group(1) == "-" else 1, match.group(2)))
        position = match.end()
    if not terms:
        raise ExpressionError("empty expression")
    return tuple(terms)


def concepts(text: str) -> tuple[str, ...]:
    return tuple(term.concept for term in parse(text))


def evaluate(text: str, values: Mapping[str, float]) -> float | None:
    total = 0.0
    for term in parse(text):
        if term.concept not in values:
            return None
        total += term.sign * values[term.concept]
    return total
