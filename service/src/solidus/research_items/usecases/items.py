from solidus.research_items.ports.facade import JudgmentTarget
from solidus.research_items.usecases.catalogue import STANDARD_JUDGMENTS


def section_item(key: str) -> str:
    return f"section:{key}"


def judgment_item(target: JudgmentTarget) -> str:
    return f"judgment:{target.kind}:{target.name}"


def title_of(target: JudgmentTarget) -> str:
    if target.kind != "statement":
        return target.name
    return next(entry.title for entry in STANDARD_JUDGMENTS if entry.key == target.name)
