import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

_PART = re.compile(
    r"(?P<space>[ \t\r\n]+)"
    r"|(?P<number>[0-9]+(?:\.[0-9]+)?)"
    r"|(?P<name>[a-z][a-z0-9_]*)"
    r"|(?P<mark>[-+*/()])"
    r"|(?P<other>.)",
    re.DOTALL,
)
_PRIOR = "prior"
_OPERAND_EXPECTED = 'expected a number, a name, "-" or "("'


@dataclass(frozen=True)
class Number:
    value: float


@dataclass(frozen=True)
class Name:
    name: str


@dataclass(frozen=True)
class Prior:
    name: str


@dataclass(frozen=True)
class Negation:
    operand: "Formula"


@dataclass(frozen=True)
class Operation:
    operator: Literal["+", "-", "*", "/"]
    left: "Formula"
    right: "Formula"


Formula = Number | Name | Prior | Negation | Operation


class FormulaError(ValueError):
    def __init__(self, reason: str, position: int) -> None:
        super().__init__(f"{reason} at position {position}")
        self.position = position


@dataclass(frozen=True)
class _Part:
    kind: Literal["number", "name", "mark", "other", "end"]
    text: str
    position: int


def _parts_of(text: str) -> list[_Part]:
    parts = [
        _Part(match.lastgroup, match.group(), match.start() + 1)
        for match in _PART.finditer(text)
        if match.lastgroup != "space"
    ]
    return [*parts, _Part("end", "", len(text) + 1)]


class _Reader:
    def __init__(self, text: str) -> None:
        self._parts = _parts_of(text)
        self._next = 0

    def formula(self) -> Formula:
        formula = self._sum()
        self._expect_end("expected an operator or the end of the formula")
        return formula

    def _sum(self) -> Formula:
        formula = self._product()
        while self._peek().text in ("+", "-"):
            operator = self._take().text
            formula = Operation(operator, formula, self._product())
        return formula

    def _product(self) -> Formula:
        formula = self._operand()
        while self._peek().text in ("*", "/"):
            operator = self._take().text
            formula = Operation(operator, formula, self._operand())
        return formula

    def _operand(self) -> Formula:
        part = self._peek()
        if part.text == "-":
            self._take()
            return Negation(self._operand())
        if part.text == "(":
            self._take()
            formula = self._sum()
            self._expect(")", 'expected an operator or ")"')
            return formula
        if part.kind == "number":
            return Number(float(self._take().text))
        if part.text == _PRIOR:
            return self._prior()
        if part.kind == "name":
            return Name(self._take().text)
        raise FormulaError(_OPERAND_EXPECTED, part.position)

    def _prior(self) -> Prior:
        self._take()
        self._expect("(", 'expected "(" after prior')
        part = self._peek()
        if part.kind != "name" or part.text == _PRIOR:
            raise FormulaError("expected a name other than prior inside prior( )", part.position)
        self._take()
        self._expect(")", 'expected ")" after the name inside prior( )')
        return Prior(part.text)

    def _expect(self, mark: str, reason: str) -> None:
        if self._peek().text != mark:
            raise FormulaError(reason, self._peek().position)
        self._take()

    def _expect_end(self, reason: str) -> None:
        if self._peek().kind != "end":
            raise FormulaError(reason, self._peek().position)

    def _peek(self) -> _Part:
        return self._parts[self._next]

    def _take(self) -> _Part:
        part = self._parts[self._next]
        self._next += 1
        return part


def parse(text: str) -> Formula:
    return _Reader(text).formula()


def names(formula: Formula) -> tuple[str, ...]:
    return tuple(dict.fromkeys(_names_in_order(formula)))


def _names_in_order(formula: Formula) -> list[str]:
    match formula:
        case Name(name) | Prior(name):
            return [name]
        case Negation(operand):
            return _names_in_order(operand)
        case Operation(_, left, right):
            return [*_names_in_order(left), *_names_in_order(right)]
    return []


def evaluate(formula: Formula, values: Mapping[str, float], prior: Mapping[str, float]) -> float | None:
    match formula:
        case Number(value):
            return value
        case Name(name):
            return _as_number(values.get(name))
        case Prior(name):
            return _as_number(prior.get(name))
        case Negation(operand):
            value = evaluate(operand, values, prior)
            return None if value is None else -value
        case Operation(operator, left, right):
            return _apply(operator, evaluate(left, values, prior), evaluate(right, values, prior))
    return None


def _as_number(value: float | None) -> float | None:
    return None if value is None else float(value)


def _apply(operator: str, left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if right == 0:
        return None
    return left / right
