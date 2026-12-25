from collections.abc import Sequence
from typing import get_args

from solidus.collection.ports.facade import StoreReader
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.kernel.facade import FigureAddress, TABLE_NAMES, ticker_symbol
from solidus.research_items.ports.facade import ItemRefused, Judgment, JudgmentLevel, Source, SourceKind
from solidus.research_items.usecases.catalogue import JUDGMENT_WORD_LIMIT
from solidus.research_items.usecases.research_ports import reading, ResearchPorts
from solidus.research_items.usecases.saving import calling_run_id, checked, latest_stamp_of, no_period
from solidus.research_items.usecases.targets import (
    addresses_of,
    malformed_target,
    missing_target_figure,
    missing_target_panel,
    parsed_target,
)

LEVELS = get_args(JudgmentLevel)
SOURCE_KINDS = get_args(SourceKind)


def save_judgment(ports: ResearchPorts, company: str, target: str, level: str, text: str,
                  sources: Sequence[dict]) -> Judgment:
    company = ticker_symbol(company)
    refusals = []
    if level not in LEVELS:
        refusals.append(f"level {level} is not a level; use one of {', '.join(LEVELS)}")
    malformed = malformed_target(target)
    refusals.extend(malformed)
    if not text.strip():
        refusals.append("text is empty; write the judgment's text")
    if not sources:
        refusals.append("a judgment needs at least one source")
    stamp = latest_stamp_of(ports, company)
    if stamp is None:
        refusals.append(no_period(company))
    if not malformed:
        refusals.extend(missing_target_figure(ports, company, parsed_target(target)))
        if stamp is not None:
            refusals.extend(missing_target_panel(ports, company, parsed_target(target)))
    refusals.extend(_source_refusals(ports, company, sources))
    if refusals:
        raise ItemRefused(refusals)
    status, findings = checked(ports, company, text, JUDGMENT_WORD_LIMIT)
    judgment = Judgment(
        company, parsed_target(target), level, text,
        tuple(Source(source["kind"], source["ref"], source.get("note") or "") for source in sources),
        status, findings, stamp, calling_run_id(), ports.now(), None)
    ports.research.save_judgment(judgment)
    return judgment


def confirm_judgment(ports: ResearchPorts, company: str, target: str) -> Judgment:
    company = ticker_symbol(company)
    malformed = malformed_target(target)
    stamp = latest_stamp_of(ports, company)
    if stamp is None:
        raise ItemRefused([*malformed, no_period(company)])
    if malformed:
        raise ItemRefused(malformed)
    wanted = parsed_target(target)
    off = missing_target_panel(ports, company, wanted)
    if off:
        raise ItemRefused(off)
    judgment = next((each for each in ports.research.judgments(company) if each.target == wanted), None)
    if judgment is None:
        raise _no_judgment(company, target)
    if judgment.confirmed_at is not None and judgment.stamp == stamp:
        return judgment
    confirmed = ports.research.confirm_judgment(company, wanted, stamp, ports.now())
    if confirmed is None:
        raise _no_judgment(company, target)
    return confirmed


def _no_judgment(company: str, target: str) -> ItemRefused:
    return ItemRefused([f"{company} has no judgment on {target}; save one with save_judgment"])


def _source_refusals(ports: ResearchPorts, company: str, sources: Sequence[dict]) -> list[str]:
    refusals = []
    with reading(ports) as reader:
        figure_sources = ports.sources_of(reader)
        for number, source in enumerate(sources, start=1):
            kind, ref = source.get("kind"), source.get("ref")
            if kind not in SOURCE_KINDS:
                refusals.append(f"source {number}: kind must be one of {', '.join(SOURCE_KINDS)}")
            elif not ref or not _is_found(reader, figure_sources, company, kind, ref):
                refusals.append(f"source {number}: {ref or 'an empty ref'} is not a figure, a saved document "
                                f"or a table of {company}")
    return refusals


def _is_found(reader: StoreReader, figure_sources: Sequence[FigureSource], company: str, kind: str,
              ref: str) -> bool:
    if kind == "table":
        return ref in TABLE_NAMES
    if kind == "document":
        return ref.startswith(f"{company}/") and bool(reader.documents_at(ref))
    source, _, rest = ref.partition(":")
    name, _, period_type = rest.rpartition(":")
    return FigureAddress(company, source, name, period_type) in addresses_of(figure_sources, company, source)
