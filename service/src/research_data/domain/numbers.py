from collections.abc import Iterable
from decimal import Decimal

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
SCALE_WORDS = {
    "thousand": "thousands", "thousands": "thousands",
    "million": "millions", "millions": "millions",
    "billion": "billions", "billions": "billions",
}
SCALE_ABBREVIATIONS = {
    "k": "thousands",
    "m": "millions", "mm": "millions", "mn": "millions", "mln": "millions",
    "b": "billions", "bn": "billions", "bln": "billions",
}
SCALE_TOKENS = {**SCALE_WORDS, **SCALE_ABBREVIATIONS}
CURRENCY_SYMBOLS = "$€£¥"
MAGNITUDE = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
END_OF_TOKEN = r"(?![^\W_])"


def alternatives(tokens: Iterable[str]) -> str:
    return "|".join(sorted(tokens, key=len, reverse=True))


def magnitude(digits: str) -> Decimal:
    return Decimal(digits.replace(",", ""))


def scale_of(token: str) -> str:
    return SCALE_TOKENS[token.lower()]
