from datetime import datetime, UTC

from solidus.figures.facade import conclusion, VERDICT_JUDGMENTS
from solidus.kernel.facade import projection_refusals, PROJECTION_CASES, ticker_symbol, VerdictInputs
from solidus.research_items.ports.facade import Section
from solidus.research_items.usecases.items import section_item
from solidus.research_items.usecases.reading import read_research_item
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.sections import store_section, VERDICT_KEY
from solidus.research_items.usecases.verdict_questions import question_refusals

RETURNS_NOTE = "The projected returns inform the reader and never change the conclusion."


def save_verdict(ports: ResearchPorts, company: str, business_fundamentals: str, management: str,
                 body: str) -> Section:
    company = ticker_symbol(company)
    inputs = ports.verdict_inputs.inputs(company)
    judgments = {"business_fundamentals": business_fundamentals, "management": management}
    refusals = [
        *(f"{name} is {judgment}; use passes or fails"
          for name, judgment in judgments.items() if judgment not in VERDICT_JUDGMENTS),
        *projection_refusals(company, inputs),
        *question_refusals(body),
    ]
    fields = {} if refusals else {**judgments, "conclusion": conclusion(**judgments), **_projection_fields(inputs)}
    return store_section(ports, company, VERDICT_KEY, body, fields, refusals)


def read_verdict(ports: ResearchPorts, company: str) -> dict:
    company = ticker_symbol(company)
    item = read_research_item(ports, company, section_item(VERDICT_KEY))
    inputs = ports.verdict_inputs.inputs(company)
    fields = item["fields"]
    return {
        "company": company,
        "state": item["state"],
        **{name: fields.get(name) for name in ("conclusion", "business_fundamentals", "management", "lens")},
        "body": item["text"],
        "findings": item["findings"],
        "needs_renewal": item["needs_renewal"],
        "rests_on": item["rests_on"],
        "returns": {case: None if inputs is None else inputs.returns[case] for case in PROJECTION_CASES},
        "returns_note": RETURNS_NOTE,
        "projection_changed_since": _changed_since(fields.get("projection_settled_at"), inputs),
    }


def _changed_since(settled_at: str | None, inputs: VerdictInputs | None) -> bool:
    if settled_at is None or inputs is None:
        return False
    return inputs.changed_at > datetime.fromisoformat(settled_at)


def _projection_fields(inputs: VerdictInputs) -> dict[str, str | None]:
    return {"lens": inputs.lens, "projection_settled_at": inputs.settled_at.astimezone(UTC).isoformat()}
