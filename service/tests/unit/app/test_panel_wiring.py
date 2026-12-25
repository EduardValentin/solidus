from fakes.panel_service import seeded_panels
from solidus.app import runtime


def test_the_panels_of_a_page_are_every_page_and_the_hidden_ones(monkeypatch):
    _, panels = seeded_panels("MINI")
    page = panels.company_layout(ticker="MINI", limit=200, offset=0)["panels"]
    hidden = page[0]["id"]
    panels.arrange_layout(ticker="MINI", panels=[{"panel_id": hidden, "hidden": True}])
    assert panels.company_layout(ticker="MINI", limit=200, offset=0)["hidden"]
    monkeypatch.setattr(runtime, "PANEL_PAGE", 2)

    assert sorted(runtime.page_panel_ids(panels, "MINI")) == sorted(panel["id"] for panel in page)
