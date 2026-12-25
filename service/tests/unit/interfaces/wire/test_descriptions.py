import asyncio
import json

from fastapi.testclient import TestClient
from mcp import Client

from fakes import operations_with
from solidus.interfaces.wire import descriptions
from solidus.interfaces.http.app import build_app
from solidus.interfaces.mcp.server import build_server

GONE = ("subject", "place_tables", "check_report", "update_index", ".raw", "tickers/")


def test_no_description_names_what_is_gone():
    texts = [value for name, value in vars(descriptions).items() if name.isupper() and isinstance(value, str)]
    texts += list(descriptions.TABLE_CONTENTS)
    assert [(word, text) for word in GONE for text in texts if word in text.lower()] == []


def test_no_route_and_no_tool_names_a_subject():
    document = TestClient(build_app(operations_with(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    assert "subject" not in json.dumps(document).lower()

    async def listing():
        async with Client(build_server(operations_with())) as client:
            return [tool.model_dump_json() for tool in (await client.list_tools()).tools]

    assert [tool for tool in asyncio.run(listing()) if "subject" in tool.lower()] == []


OPENING_SENTENCES = {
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
    "save_section": "Saves one research section of a company, replacing the one under that key, and checks it.",
    "save_judgment": "Saves a judgment on one target of a company, replacing the one there, and checks its text.",
    "confirm_judgment": "Confirms that a judgment still holds, stamping it with the company's latest period.",
    "read_research": "Lists every research item of a company, saved or not, with its state and whether it needs renewal.",
    "read_research_item": "Shows one research item with its text, sources, findings and fields.",
}
RESEARCH_DESCRIPTIONS = ("SAVE_SECTION", "SAVE_JUDGMENT", "CONFIRM_JUDGMENT", "READ_RESEARCH", "READ_RESEARCH_ITEM")


def test_each_research_description_is_at_most_sixty_words():
    assert [name for name in RESEARCH_DESCRIPTIONS if len(getattr(descriptions, name).split()) > 60] == []


def test_each_company_operation_opens_with_its_sentence_as_a_tool_and_as_a_route():
    async def listing():
        async with Client(build_server(operations_with())) as client:
            return {tool.name: tool.description for tool in (await client.list_tools()).tools}

    tools = asyncio.run(listing())
    document = TestClient(build_app(operations_with(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    routes = {operation["operationId"].split("_api_")[0]: operation["description"]
              for methods in document["paths"].values() for operation in methods.values()
              if "description" in operation}
    for name, sentence in OPENING_SENTENCES.items():
        assert tools[name].split("\n", 1)[0] == sentence, name
        assert routes[name].split("\n", 1)[0] == sentence, name
