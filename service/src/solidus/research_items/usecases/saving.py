from solidus.companies.ports.facade import NotFound
from solidus.kernel.facade import calling_run
from solidus.research_items.ports.facade import Finding, ItemStatus, Stamp
from solidus.research_items.usecases.cited_figures import findings_of, supporting_figures
from solidus.research_items.usecases.renewal import latest_stamp
from solidus.research_items.usecases.research_ports import reading, ResearchPorts


# On a section withheld from a run: `run`; `saved` once that run has saved it again; and, once what was cut has
# been read for sense, the `figures` it then held, so that later saves are repairs
HELD = "held"
UNREAD = Finding("unread", 0, "cut after a review and not yet read for sense")


def latest_stamp_of(ports: ResearchPorts, company: str) -> Stamp | None:
    with reading(ports) as reader:
        if reader.known_company(company) is None:
            raise NotFound(f"{company} is not loaded; load it with request_load first")
        return latest_stamp(reader.line_item_values(company))


def no_period(company: str) -> str:
    return f"{company} has no reported period yet; refresh it first"


def checked(ports: ResearchPorts, company: str, text: str, word_limit: int) -> tuple[ItemStatus, tuple[Finding, ...]]:
    findings = findings_of(text, word_limit, supporting_figures(ports, company), company)
    return ("has_findings" if findings else "passed"), findings


def calling_run_id() -> int | None:
    caller = calling_run.get()
    return None if caller is None else caller.run_id
