import difflib
import re

CHANGED_RATIO_MIN = 0.4
CHANGED_RATIO_MAX = 0.95


def risk_changes(previous: str, current: str) -> dict:
    before, after = _paragraphs(previous), _paragraphs(current)
    matched: set[int] = set()
    removed: list[str] = []
    changed: list[dict] = []
    for paragraph in before:
        match = _best_match(paragraph, after)
        if match is None or match[1] < CHANGED_RATIO_MIN:
            removed.append(paragraph)
            continue
        index, ratio = match
        matched.add(index)
        if ratio <= CHANGED_RATIO_MAX:
            changed.append({"before": paragraph, "after": after[index], "ratio": ratio})
    added = [paragraph for index, paragraph in enumerate(after) if index not in matched]
    return {"added": added, "removed": removed, "changed": changed}


def _paragraphs(text: str) -> list[str]:
    return [" ".join(part.split()) for part in re.split(r"\n\s*\n", text) if part.strip()]


def _best_match(paragraph: str, candidates: list[str]) -> tuple[int, float] | None:
    ratios = [(index, difflib.SequenceMatcher(None, paragraph, candidate).ratio())
              for index, candidate in enumerate(candidates)]
    return max(ratios, key=lambda pair: pair[1], default=None)
