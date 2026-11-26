import re
from collections.abc import Mapping
from dataclasses import dataclass

START = "<!-- table: {spec} -->"
END = "<!-- end table -->"

_START_LINE = re.compile(r"<!-- table: (.+) -->")


@dataclass(frozen=True)
class Marker:
    spec: str
    line: int
    content: str | None


@dataclass(frozen=True)
class _Block:
    spec: str
    start: int
    end: int | None


def markers(text: str) -> list[Marker]:
    lines = _lines(text)
    return [Marker(block.spec, block.start + 1,
                   None if block.end is None else "".join(lines[block.start + 1:block.end]))
            for block in _blocks(lines)]


def with_tables(text: str, tables: Mapping[str, str]) -> str:
    lines = _lines(text)
    default_ending = next((_ending(line) for line in lines if _ending(line)), "\n")
    placed: list[str] = []
    cursor = 0
    for block in _blocks(lines):
        if block.spec not in tables:
            continue
        placed.extend(lines[cursor:block.start + 1])
        start_line = lines[block.start]
        ending = _ending(start_line) or default_ending
        if not _ending(start_line):
            placed[-1] += ending
        body = [ending, *(f"{row}{ending}" for row in tables[block.spec].removesuffix("\n").split("\n")), ending]
        if block.end is None:
            placed.extend(body)
            placed.append(END + (ending if _ending(start_line) else ""))
            cursor = block.start + 1
        else:
            placed.extend(body)
            cursor = block.end
    placed.extend(lines[cursor:])
    return "".join(placed)


def outside_tables(text: str) -> list[tuple[int, str]]:
    lines = [_body(line) for line in _lines(text)]
    skipped: set[int] = set()
    for block in _blocks(_lines(text)):
        skipped.update(range(block.start, (block.start if block.end is None else block.end) + 1))
    return [(number + 1, line) for number, line in enumerate(lines) if number not in skipped]


def _blocks(lines: list[str]) -> list[_Block]:
    blocks = []
    start = None
    spec = ""
    for number, line in enumerate(lines):
        body = _body(line)
        found = _START_LINE.fullmatch(body)
        if found and start is not None:
            blocks.append(_Block(spec, start, None))
        if found:
            start, spec = number, found.group(1)
        elif body == END and start is not None:
            blocks.append(_Block(spec, start, number))
            start = None
    if start is not None:
        blocks.append(_Block(spec, start, None))
    return blocks


def _lines(text: str) -> list[str]:
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _body(line: str) -> str:
    return line.removesuffix("\n").removesuffix("\r")


def _ending(line: str) -> str:
    return line[len(_body(line)):]
