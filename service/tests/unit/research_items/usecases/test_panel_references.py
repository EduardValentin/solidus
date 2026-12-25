from solidus.research_items.usecases.facade import findings_of, ResearchService
from solidus.research_items.usecases.panel_references import panel_references, word_count


def test_a_reference_alone_on_its_line_is_read_with_its_line():
    text = "It sells shoes.\n\n[[panel:7]]\n  [[panel:012]]  \nSee [[panel:8]].\n[[Panel:9]]\n[[panel:x]]"

    assert panel_references(text) == [(3, "7"), (4, "012")]


def test_a_reference_counts_as_no_word_and_no_figure():
    text = "It sells shoes.\n\n  [[panel:7]]  "

    assert word_count(text) == 3
    assert findings_of(text, 3, (), "MINI") == ()


def test_a_reference_counts_as_no_word_when_saved_and_when_read(ports):
    service = ResearchService(ports)
    saved = service.save_section(company="MINI", key="business", body="It sells shoes.\n[[panel:12]]")
    read = service.read_research_item(company="MINI", item="section:business")

    assert (saved["words"], read["words"]) == (3, 3)
