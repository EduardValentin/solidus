import anyio

from mcp import Client

from fakes import operations_with, seeded_panels
from solidus.interfaces.mcp.server import build_server


def call(service, name: str, arguments: dict) -> dict:
    async def calling():
        async with Client(build_server(operations_with(panels=service))) as client:
            result = await client.call_tool(name, arguments)
        assert not result.is_error
        return result.structured_content

    return anyio.run(calling)


def test_a_refused_panel_returns_every_reason():
    _, service = seeded_panels("ALFA")

    answer = call(service, "save_panel", {"ticker": "ALFA", "panel": {"key": "Sales", "type": "pie", "title": "S"}})

    assert answer["reasons"][0].startswith("pie is not a panel type")
    assert answer["reasons"][1].startswith("the key Sales must be")
    assert answer["error"] == "; ".join(answer["reasons"])


def test_a_panel_is_saved_read_and_removed_through_the_tools():
    _, service = seeded_panels("ALFA")
    panel = {"key": "sales", "type": "figure", "title": "Sales",
             "series": [{"key": "revenue", "figure": {"source": "line_item", "name": "revenue"}}]}

    saved = call(service, "save_panel", {"ticker": "ALFA", "panel": panel})
    data = call(service, "panel_data", {"ticker": "ALFA", "panel_id": saved["id"]})

    assert data["series"][0]["points"][0]["value"] == 5e6
    assert saved in call(service, "company_layout", {"ticker": "ALFA"})["panels"]
    assert call(service, "remove_panel", {"ticker": "ALFA", "panel_id": saved["id"]})["removed"] is True
    assert call(service, "panel_data", {"ticker": "ALFA", "panel_id": saved["id"]}) == {
        "error": f"no panel {saved['id']}"}
