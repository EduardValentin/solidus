"""Compares a result file of the check set with the baseline."""
import argparse
import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE_NAME = "tools/check_set/baseline.json"
BASELINE = ROOT / BASELINE_NAME
FORMAT = 1
PASSING = ("at_once", "after_one_fix", "after_two_fixes")
TOKEN_KINDS = ("input", "output", "cache_read", "cache_write")


@dataclass(frozen=True)
class Change:
    ticker: str
    name: str
    old: str
    new: str


@dataclass(frozen=True)
class OnlyInOne:
    ticker: str
    name: str
    side: str


@dataclass(frozen=True)
class Differences:
    level_changes: list[Change]
    stopped_passing: list[Change]
    only_in_one: list[OnlyInOne]


class Unreadable(Exception):
    pass


def differences(baseline: Mapping, result: Mapping) -> Differences:
    found = Differences([], [], [])
    for ticker, old, new in _finished_in_both(baseline, result):
        for target in sorted(old["judgments"].keys() | new["judgments"].keys()):
            levels = old["judgments"].get(target, "missing"), new["judgments"].get(target, "missing")
            if levels[0] != levels[1]:
                found.level_changes.append(Change(ticker, target, *levels))
        for key in sorted(old["sections"].keys() | new["sections"].keys()):
            before, after = old["sections"].get(key), new["sections"].get(key)
            if before is None or after is None:
                found.only_in_one.append(OnlyInOne(ticker, key, "result" if before is None else "baseline"))
            elif before in PASSING and after not in PASSING:
                found.stopped_passing.append(Change(ticker, key, before, after))
    return found


def report(baseline: Mapping, result: Mapping, baseline_file: str = "the baseline",
           result_file: str = "the result") -> tuple[str, int]:
    found = differences(baseline, result)
    compared = {ticker: (old, new) for ticker, old, new in _finished_in_both(baseline, result)}
    lines = []
    for ticker in _tickers(baseline, result):
        if ticker not in compared:
            lines += [f"{ticker} has no finished run in {name}; it is left out of the comparison"
                      for name, file in ((baseline_file, baseline), (result_file, result))
                      if not _finished(file, ticker)]
            continue
        lines.append(ticker)
        lines += [f"  judgment {change.name}: {change.old}, now {change.new}"
                  for change in found.level_changes if change.ticker == ticker]
        lines += [f"  section {change.name}: {change.old}, now {change.new}"
                  for change in found.stopped_passing if change.ticker == ticker]
        lines += [f"  section {only.name}: only in the {only.side}"
                  for only in found.only_in_one if only.ticker == ticker]
        lines += [f"  {line}" for line in _side_by_side(*compared[ticker])]
    lines += _agent_file_lines(baseline["agent_files"], result["agent_files"])
    return "\n".join(lines), 1 if found.level_changes or found.stopped_passing else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="check_set.compare", description=__doc__)
    parser.add_argument("result", help="a result file of check_set.run")
    parser.add_argument("--baseline", help=f"the file to compare with, default {BASELINE_NAME}")
    arguments = parser.parse_args(argv)
    baseline_file = arguments.baseline or BASELINE_NAME
    baseline_path = Path(arguments.baseline) if arguments.baseline else BASELINE
    try:
        if not baseline_path.exists():
            raise Unreadable(f"{baseline_file} does not exist; copy a result file there and commit it")
        text, code = report(_read(baseline_path, baseline_file), _read(Path(arguments.result), arguments.result),
                            baseline_file, arguments.result)
    except Unreadable as error:
        print(error, file=sys.stderr)
        return 2
    print(text)
    return code


def _read(path: Path, name: str) -> dict:
    refusal = Unreadable(f"{name} is not a check-set result of format {FORMAT}")
    try:
        content = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise refusal from error
    if (not isinstance(content, dict) or content.get("format") != FORMAT
            or not all(isinstance(content.get(key), dict) for key in ("companies", "agent_files"))):
        raise refusal
    try:
        report(content, content)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise refusal from error
    return content


def _tickers(baseline: Mapping, result: Mapping) -> list[str]:
    return list(dict.fromkeys([*baseline["companies"], *result["companies"]]))


def _finished(file: Mapping, ticker: str) -> bool:
    return file["companies"].get(ticker, {}).get("status") == "completed"


def _finished_in_both(baseline: Mapping, result: Mapping) -> list[tuple[str, Mapping, Mapping]]:
    return [(ticker, baseline["companies"][ticker], result["companies"][ticker])
            for ticker in _tickers(baseline, result) if _finished(baseline, ticker) and _finished(result, ticker)]


def _side_by_side(old: Mapping, new: Mapping) -> list[str]:
    lines = [f"estimated price: {_price(old['estimated_usd'])} and {_price(new['estimated_usd'])}",
             f"duration in seconds: {_figure(old['duration_seconds'])} and {_figure(new['duration_seconds'])}"]
    before, after = ({usage["model"]: usage for usage in company["usage"]} for company in (old, new))
    lines += [f"{model} {kind.replace('_', ' ')} tokens: {_figure(before.get(model, {}).get(f'{kind}_tokens'))}"
              f" and {_figure(after.get(model, {}).get(f'{kind}_tokens'))}"
              for model in sorted(before.keys() | after.keys()) for kind in TOKEN_KINDS]
    return lines


def _price(usd: float | None) -> str:
    return "none" if usd is None else f"{usd:.2f}"


def _figure(value: int | None) -> str:
    return "none" if value is None else str(value)


def _agent_file_lines(old: Mapping, new: Mapping) -> list[str]:
    lines = []
    for path in sorted(old.keys() | new.keys()):
        if old.get(path) != new.get(path):
            change = "added" if path not in old else "removed" if path not in new else "changed"
            lines.append(f"agent file {path}: {change}")
    return lines


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
