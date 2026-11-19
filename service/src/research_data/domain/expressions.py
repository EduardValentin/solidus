import re
from collections.abc import Mapping
from dataclasses import dataclass

_CONCEPT = r"[a-z0-9-]+:[A-Za-z0-9]+"
_EXPRESSION = re.compile(rf"\s*[+-]?\s*{_CONCEPT}(?:\s*[+-]\s*{_CONCEPT})*\s*")
_TERM = re.compile(rf"([+-])?\s*({_CONCEPT})")


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True)
class Term:
    sign: int
    concept: str


def parse(text: str) -> tuple[Term, ...]:
    if _EXPRESSION.fullmatch(text) is None:
        raise ExpressionError(f"not a signed sum of concepts: {text!r}")
    return tuple(
        Term(-1 if sign == "-" else 1, concept) for sign, concept in _TERM.findall(text)
    )


def concepts(text: str) -> tuple[str, ...]:
    return tuple(term.concept for term in parse(text))


def evaluate(text: str, values: Mapping[str, float]) -> float | None:
    total = 0.0
    for term in parse(text):
        if term.concept not in values:
            return None
        total += term.sign * values[term.concept]
    return total
