import asyncio
import json

from fastapi.testclient import TestClient
from mcp import Client

from fakes import RecordingOperations
from research_data.interfaces import descriptions
from research_data.interfaces.http.app import build_app
from research_data.interfaces.mcp.server import build_server

GONE = ("subject", "place_tables", "check_report", "update_index", ".raw", "tickers/")


def test_no_description_names_what_is_gone():
    texts = [value for name, value in vars(descriptions).items() if name.isupper() and isinstance(value, str)]
    texts += list(descriptions.TABLE_CONTENTS)
    assert [(word, text) for word in GONE for text in texts if word in text.lower()] == []


def test_no_route_and_no_tool_names_a_subject():
    document = TestClient(build_app(RecordingOperations(), allowed_hosts=("testserver",))).get("/openapi.json").json()
    assert "subject" not in json.dumps(document).lower()

    async def listing():
        async with Client(build_server(RecordingOperations())) as client:
            return [tool.model_dump_json() for tool in (await client.list_tools()).tools]

    assert [tool for tool in asyncio.run(listing()) if "subject" in tool.lower()] == []
