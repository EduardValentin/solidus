from solidus.companies.ports.facade import CompanySigns
from solidus.research_items.usecases.items import renewed_by_of
from solidus.research_items.usecases.renewal import latest_stamp, needs_renewal
from solidus.research_items.usecases.research_ports import reading, ResearchPorts
from solidus.research_items.usecases.sections import VERDICT_KEY


class ResearchSignSource:
    def __init__(self, ports: ResearchPorts) -> None:
        self._ports = ports

    def signs(self, company: str) -> CompanySigns:
        items = [*self._ports.research.sections(company), *self._ports.research.judgments(company)]
        if not items:
            return CompanySigns(None, ())
        with reading(self._ports) as reader:
            latest = latest_stamp(reader.line_item_values(company))
        due = sum(latest is not None and needs_renewal(renewed_by_of(item), item.stamp, latest) for item in items)
        depth = "researched" if has_passed_research(self._ports, company) else None
        return CompanySigns(depth, (f"{due} research items need renewal",) if due else ())


def has_passed_research(ports: ResearchPorts, company: str) -> bool:
    """A judgment is no research, and the verdict rests on the research: only a passed section of another key is."""
    return any(section.status == "passed" and section.key != VERDICT_KEY
               for section in ports.research.sections(company))
