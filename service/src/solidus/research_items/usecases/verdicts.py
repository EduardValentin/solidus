from datetime import UTC

from solidus.figures.facade import conclusion, VERDICT_JUDGMENTS
from solidus.kernel.facade import projection_refusals, ticker_symbol, VerdictInputs
from solidus.research_items.ports.facade import Section
from solidus.research_items.usecases.research_ports import ResearchPorts
from solidus.research_items.usecases.sections import store_section, VERDICT_KEY
from solidus.research_items.usecases.verdict_questions import question_refusals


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


def _projection_fields(inputs: VerdictInputs) -> dict[str, str | None]:
    return {"lens": inputs.lens, "projection_settled_at": inputs.settled_at.astimezone(UTC).isoformat()}
