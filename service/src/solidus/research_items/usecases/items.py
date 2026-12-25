from solidus.research_items.ports.facade import Judgment, JudgmentEntry, JudgmentTarget, RenewedBy, Section
from solidus.research_items.usecases.catalogue import ASKED_JUDGMENT_RENEWED_BY, section_entry, STANDARD_JUDGMENTS


def section_item(key: str) -> str:
    return f"section:{key}"


def judgment_item(target: JudgmentTarget) -> str:
    return f"judgment:{target.kind}:{target.name}"


def standard_entry(target: JudgmentTarget) -> JudgmentEntry | None:
    if target.kind != "statement":
        return None
    return next((entry for entry in STANDARD_JUDGMENTS if entry.key == target.name), None)


def title_of(target: JudgmentTarget) -> str:
    entry = standard_entry(target)
    return target.name if entry is None else entry.title


def judgment_renewed_by(target: JudgmentTarget) -> RenewedBy:
    entry = standard_entry(target)
    return ASKED_JUDGMENT_RENEWED_BY if entry is None else entry.renewed_by


def renewed_by_of(saved: Section | Judgment) -> RenewedBy:
    if isinstance(saved, Section):
        return section_entry(saved.key).renewed_by
    return judgment_renewed_by(saved.target)
