import asyncio
import json

from fastapi.testclient import TestClient
from mcp import Client

from fakes import operations_with, tool_server
from solidus.interfaces.wire import descriptions
from solidus.interfaces.http.app import build_app

GONE = ("subject", "place_tables", "check_report", "update_index", ".raw", "tickers/", "compute_projections", "projection_summary")


def test_no_description_names_what_is_gone():
    texts = [value for name, value in vars(descriptions).items() if name.isupper() and isinstance(value, str)]
    texts += list(descriptions.TABLE_CONTENTS)
    assert [(word, text) for word in GONE for text in texts if word in text.lower()] == []


def test_no_route_and_no_tool_names_a_subject():
    document = TestClient(build_app(operations_with(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    assert "subject" not in json.dumps(document).lower()

    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return [tool.model_dump_json() for tool in (await client.list_tools()).tools]

    assert [tool for tool in asyncio.run(listing()) if "subject" in tool.lower()] == []


OPENING_SENTENCES = {
    "preview_quarter_update": "Shows what a quarter update would renew for a company, with its budget, and changes "
                              "nothing.",
    "declare_no_breakdown": "Declares that a company reports no revenue breakdown of one kind (segments, regions, "
                            "products or channels), so open_company stops listing it as a gap.",
    "list_companies": "Lists every company the service knows, with its depth, its data age and the jobs waiting for it.",
    "search_companies": "Searches the SEC's list of companies by ticker and by name.",
    "request_load": "Asks for a company to be loaded and answers at once with the job that loads it.",
    "request_refresh": "Asks for a known company's data to be collected again and answers at once with the job.",
    "open_company": "Shows a company's status, and queues a refresh when its data is more than seven days old.",
    "set_favourite": "Marks or unmarks a company as a favourite.",
    "add_peer": "Links a company as a peer of another, and queues the peer's load when it is not loaded.",
    "remove_peer": "Removes a peer link and leaves the peer loaded.",
    "job": "Shows one job: its kind, company, status, progress and error.",
    "list_figures": "Lists every figure a company has, each with its address, its label and its unit, and no values.",
    "resolve_figure": "Shows one figure of a company by its address: its label, its unit and its value for each period, each with a status.",
    "explain_figure": "Explains one figure of a company: what it means, how it was worked out, and where its latest value sits in the company's history and among its peers.",
    "list_explanations": "Lists the stored explanations of one kind, such as panel types or statuses.",
    "company_layout": "Shows a company's page: its layout template and every panel on it, in place.",
    "panel_data": "Computes one panel's data for a company from stored figures.",
    "save_panel": "Saves a panel on a company's page, replacing the company's panel with the same key.",
    "list_panel_lines": "Lists what a company's page names: its shown panels, their series and the rows of their "
                        "tables, without values.",
    "replace_panel": "Replaces one panel, of a company or of a layout template, by its id.",
    "remove_panel": "Removes one panel by its id.",
    "arrange_layout": "Stores how one company's page is arranged: the order of its panels, their tabs, their levels of "
                      "detail, their titles and which are hidden.",
    "save_section": "Saves one research section of a company, replacing the one under that key, and checks it.",
    "save_judgment": "Saves a judgment on one target of a company, replacing the one there, and checks its text.",
    "confirm_judgment": "Confirms that a judgment still holds, stamping it with the company's latest period.",
    "read_research": "Lists every research item of a company, saved or not, with its state and whether it needs renewal.",
    "read_research_item": "Shows one research item with its text, sources, findings and fields.",
    "save_verdict": "Saves a company's verdict from two judgments, replacing the earlier one, and checks its text.",
    "read_verdict": "Shows a company's verdict with the projected yearly returns of this moment.",
    "list_documents": "Lists a company's saved documents, newest period first.",
    "search_documents": "Finds a phrase in a company's saved documents, whatever its case and spacing.",
    "read_document": "Reads a range of numbered lines of one saved document.",
    "save_projection_tree": "Stores a company's projection tree, with values for its cases.",
    "set_projection_values": "Changes values of one projection case and recalculates every valued case.",
    "set_projection_reasoning": "Sets the lens, the rationale and the assumptions' bases of a company's projection.",
    "settle_projection": "Marks a company's projection as settled by the owner.",
    "read_projection": "Shows a company's projection: its tree, its three cases and its state.",
    "read_projection_tracking": "Shows whether each assumption of a company's projection is on track against what "
                                "it has reported.",
    "list_projections": "Lists every company's projection with each case's yearly return, share price and status "
                        "counts.",
    "start_run": "Starts agent work on one company and answers at once with the queued run.",
    "run": "Shows one run: its status, result, error, tokens used and estimated price.",
    "list_runs": "Lists runs of agent work, newest first.",
    "list_run_kinds": "Lists the kinds of run that can be started, each with its default budget.",
    "run_events": "Reads what a run did, as numbered events after a given number.",
    "cancel_run": "Cancels a queued or running run.",
    "read_usage": "Lists agent runs with the tokens and the estimated price of each, and totals per company and per "
                  "kind of work.",
    "define_kpi": "Defines a KPI to track for one company, replacing the one of that name; no value is stored.",
    "record_kpi_value": "Records a KPI's value for one period, only if the quoted passage of a saved document holds "
                        "that number.",
    "list_kpis": "Lists a company's KPIs, each with its latest value and the period still waiting to be read.",
    "read_kpis_by_rule": "Reads a company's waiting KPIs from the same table row as their last value, with no agent.",
    "send_message": "Sends the owner's question or follow-up about a company and answers at once with the run "
                    "that writes the reply.",
    "retry_message": "Sends a message again whose reply failed, was cancelled or reached its budget.",
    "thread": "Shows a company's questions, latest activity first, each with its replies, its follow-ups and their "
              "state.",
    "continue_run": "Continues a failed, cancelled or budget-reached run.",
    "list_layout_templates": "Lists the layout templates, each with its number of panels and of companies following "
        "it.",
    "layout_template": "Shows one layout template with its panels.",
    "create_layout_template": "Creates a layout template, empty or as a copy of another.",
    "update_layout_template": "Renames a layout template, marks it as the default, or stores the order, levels, "
        "tabs and titles of its panels.",
    "delete_layout_template": "Deletes a layout template and returns its companies to the default.",
    "choose_layout_template": "Chooses the layout template a company's page follows.",
    "save_layout_as_template": "Saves a company's page as a new layout template.",
}
TOOL_ONLY_OPENING_SENTENCES = {
    "report_findings": "Records what a reviewer found on the step that calls it, replacing what the step reported "
                       "before.",
}
RESEARCH_DESCRIPTIONS = ("SAVE_SECTION", "SAVE_JUDGMENT", "CONFIRM_JUDGMENT", "READ_RESEARCH", "READ_RESEARCH_ITEM")


def test_each_research_description_is_at_most_sixty_words():
    assert [name for name in RESEARCH_DESCRIPTIONS if len(getattr(descriptions, name).split()) > 60] == []

AT_MOST_60_WORDS = (
    "explain_figure", "list_explanations", "company_layout", "list_panel_lines", "panel_data", "save_panel", "replace_panel",
    "remove_panel", "list_documents", "search_documents", "read_document", "save_projection_tree",
    "set_projection_values", "set_projection_reasoning", "settle_projection", "read_projection",
    "read_projection_tracking",
    "list_projections", "start_run", "run", "list_runs", "list_run_kinds", "run_events", "cancel_run",
    "continue_run", "report_findings", "define_kpi", "record_kpi_value", "list_kpis", "arrange_layout",
    "read_kpis_by_rule", "save_verdict", "read_verdict", "send_message", "retry_message", "thread",
    "read_usage", "list_layout_templates", "layout_template", "create_layout_template", "update_layout_template",
    "delete_layout_template", "choose_layout_template", "save_layout_as_template",
    "preview_quarter_update",
)


def test_new_tool_descriptions_are_at_most_60_words():
    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return {tool.name: tool.description for tool in (await client.list_tools()).tools}

    tools = asyncio.run(listing())
    assert {name: len(tools[name].split()) for name in AT_MOST_60_WORDS if len(tools[name].split()) > 60} == {}


def test_each_company_operation_opens_with_its_sentence_as_a_tool_and_as_a_route():
    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return {tool.name: tool.description for tool in (await client.list_tools()).tools}

    tools = asyncio.run(listing())
    document = TestClient(build_app(operations_with(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    routes = {operation["operationId"].split("_api_")[0]: operation["description"]
              for methods in document["paths"].values() for operation in methods.values()
              if "description" in operation}
    for name, sentence in OPENING_SENTENCES.items():
        assert tools[name].split("\n", 1)[0] == sentence, name
        assert routes[name].split("\n", 1)[0] == sentence, name
    for name, sentence in TOOL_ONLY_OPENING_SENTENCES.items():
        assert tools[name].split("\n", 1)[0] == sentence, name


def test_the_no_breakdown_declaration_is_described_once_and_in_at_most_60_words():
    async def listing():
        async with Client(tool_server(operations_with())) as client:
            return {tool.name: tool.description for tool in (await client.list_tools()).tools}

    document = TestClient(build_app(operations_with(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    route = document["paths"]["/api/companies/{ticker}/no-breakdown"]["post"]["description"]

    assert asyncio.run(listing())["declare_no_breakdown"] == route == descriptions.DECLARE_NO_BREAKDOWN
    assert len(route.split()) <= 60
