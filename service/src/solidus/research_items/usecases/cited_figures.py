import re
from collections.abc import Iterable, Iterator, Sequence

from solidus.collection.ports.facade import StoreReader
from solidus.collection.usecases.facade import report_data
from solidus.figure_addresses.ports.facade import FigureSource
from solidus.figure_addresses.usecases.facade import addresses, resolve
from solidus.kernel.facade import LineItemValue, QUARTER_TABLE, ReportData, TABLE_NAMES
from solidus.reports.citations.facade import cited_figures, CitedFigure, supports
from solidus.reports.tables.facade import build_table, Figure
from solidus.research_items.ports.facade import Finding
from solidus.research_items.usecases.prose_rules import prose_findings
from solidus.research_items.usecases.remembering_reader import RememberingReader
from solidus.research_items.usecases.research_ports import reading, ResearchPorts

UNREADABLE, AMBIGUOUS, UNMARKED = "unreadable", "ambiguous", "unmarked"
FENCE_LINE = re.compile(r" {0,3}(?:`{3,}|~{3,})")
FENCE_MARK = re.compile(r"`{3,}|~{3,}")
FRONT_MATTER_OPENING = "---"


def supporting_figures(ports: ResearchPorts, company: str) -> Sequence[Figure]:
    with reading(ports) as opened:
        reader = RememberingReader(opened)
        return tuple(dict.fromkeys([
            *_addressed_figures(ports.sources_of(reader), company),
            *_table_figures(reader, company),
            *(Figure(figure.value, figure.unit) for figure in reader.text_figures(company)),
        ]))


def reported_quarters(ports: ResearchPorts, company: str) -> tuple[str, ...]:
    with reading(ports) as reader:
        return quarters_of(reader.line_item_values(company))


def findings_of(text: str, word_limit: int, supporting: Sequence[Figure], company: str) -> tuple[Finding, ...]:
    found = [*prose_findings(text, word_limit), *_figure_findings(text, supporting, company)]
    return tuple(sorted(found, key=lambda finding: finding.line))


def written_figures(text: str) -> dict[str, str]:
    """Every figure the text cites, by what it says whatever its spelling, with the words that say it first."""
    written: dict[str, str] = {}
    for cited in cited_figures(_with_nothing_hidden(text)):
        if cited.kind != UNMARKED:
            written.setdefault(f"{cited.kind} {cited.number} {cited.scale}", cited.text)
    return written


def _addressed_figures(sources: Sequence[FigureSource], company: str) -> Iterator[Figure]:
    for listed in addresses(sources, company):
        series = resolve(sources, listed.address)
        for point in series.points:
            if point.value is not None:
                yield Figure(point.value, series.unit)


def _table_figures(reader: StoreReader, company: str) -> Iterator[Figure]:
    data = report_data(reader, company)
    for spec in _table_specs(data):
        yield from _figures_of_table(spec, data)


def _table_specs(data: ReportData) -> Iterator[str]:
    for name in TABLE_NAMES:
        if name == QUARTER_TABLE:
            yield from (f"{name} {quarter}" for quarter in quarters_of(data.company.values))
        else:
            yield name


def _figures_of_table(spec: str, data: ReportData) -> tuple[Figure, ...]:
    try:
        return build_table(spec, data).figures
    except ValueError:  # the company has no data for this table
        return ()


def quarters_of(values: Iterable[LineItemValue]) -> tuple[str, ...]:
    quarters = {(value.fiscal_year, value.fiscal_quarter) for value in values
                if value.period_type == "Q" and value.value is not None}
    return tuple(f"FY{year}Q{number}" for year, number in sorted(quarters, reverse=True))


def _figure_findings(text: str, supporting: Sequence[Figure], company: str) -> Iterator[Finding]:
    for cited in cited_figures(_with_nothing_hidden(text)):
        if cited.kind == UNREADABLE:
            yield Finding("unreadable_scale", cited.line,
                          f"the scale of {cited.text} cannot be read; write million or billion in full")
        elif cited.kind == AMBIGUOUS:
            yield Finding("ambiguous_scale", cited.line, f'write the scale or "per share" with {cited.text}')
        elif cited.kind != UNMARKED and not _is_supported(cited, supporting):
            yield Finding("unsupported_figure", cited.line, (
                f"{cited.text} is not a stored figure of {company}; correct it from a table or a figure address, "
                "or record it from its document with record_text_figure"))


def _is_supported(cited: CitedFigure, supporting: Sequence[Figure]) -> bool:
    return any(supports(figure, cited) for figure in supporting)


def _with_nothing_hidden(text: str) -> Iterator[tuple[int, str]]:
    for number, line in enumerate(text.splitlines(), start=1):
        if number == 1 and line.rstrip() == FRONT_MATTER_OPENING:
            line = ""
        elif FENCE_LINE.match(line):
            line = FENCE_MARK.sub(" ", line)
        yield number, line
