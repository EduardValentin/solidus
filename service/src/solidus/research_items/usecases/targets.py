import re
from collections.abc import Sequence
from typing import get_args

from solidus.figure_addresses.ports.facade import FigureSource
from solidus.kernel.facade import FigureAddress, ticker_symbol
from solidus.research_items.ports.facade import JudgmentTarget, TargetKind
from solidus.research_items.usecases.catalogue import STANDARD_JUDGMENTS
from solidus.research_items.usecases.panel_references import ids_off_page, off_page
from solidus.research_items.usecases.research_ports import reading, ResearchPorts

WRITTEN_AS = "write statement:<key>, line:<source>:<name>, panel:<id> or kpi:<name>"
PANEL_ID = re.compile(r"[0-9]+")


def target_refusals(ports: ResearchPorts, company: str, target: str) -> list[str]:
    company, parsed = ticker_symbol(company), parsed_target(target)
    return malformed_target(target) or [*missing_target_figure(ports, company, parsed),
                                        *missing_target_panel(ports, company, parsed)]


def parsed_target(target: str) -> JudgmentTarget:
    kind, _, name = target.partition(":")
    return JudgmentTarget(kind, name)


def malformed_target(target: str) -> list[str]:
    parsed = parsed_target(target)
    if not _is_written_well(parsed):
        return [f"target {target} is not a target; {WRITTEN_AS}"]
    keys = [entry.key for entry in STANDARD_JUDGMENTS]
    if parsed.kind == "statement" and parsed.name not in keys:
        return [f"statement {parsed.name} is not a standard judgment; use one of {', '.join(keys)}"]
    return []


def missing_target_figure(ports: ResearchPorts, company: str, target: JudgmentTarget) -> list[str]:
    if target.kind not in ("line", "kpi"):
        return []
    source, _, name = target.name.partition(":") if target.kind == "line" else ("kpi", "", target.name)
    with reading(ports) as reader:
        found = any(address.name == name for address in addresses_of(ports.sources_of(reader), company, source))
    return [] if found else [f"{company} has no figure {source}:{name}; list them with list_figures"]


def missing_target_panel(ports: ResearchPorts, company: str, target: JudgmentTarget) -> list[str]:
    if target.kind != "panel" or not ids_off_page(ports, company, [target.name]):
        return []
    return [off_page(company, target.name)]


def addresses_of(sources: Sequence[FigureSource], company: str, source: str) -> list[FigureAddress]:
    return [series.address for each in sources if each.name == source for series in each.addresses(company)]


def _is_written_well(target: JudgmentTarget) -> bool:
    if target.kind not in get_args(TargetKind) or not target.name:
        return False
    if target.kind == "panel":
        return PANEL_ID.fullmatch(target.name) is not None
    if target.kind == "line":
        source, _, name = target.name.partition(":")
        return bool(source and name)
    return True
