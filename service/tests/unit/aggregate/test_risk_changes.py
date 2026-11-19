from research_data.aggregate.risk_changes import risk_changes


def test_added_removed_and_changed_paragraphs_are_found():
    previous = (
        "Macroeconomic conditions affect our results.\n\n"
        "Supply chain concentration in China.\n\n"
        "Foreign exchange volatility."
    )
    current = (
        "Macroeconomic conditions, including tariffs, affect our results.\n\n"
        "Supply chain concentration in China.\n\n"
        "AI competition from new entrants."
    )
    changes = risk_changes(previous, current)
    assert changes["added"] == ["AI competition from new entrants."]
    assert changes["removed"] == ["Foreign exchange volatility."]
    [changed] = changes["changed"]
    assert changed["before"] == "Macroeconomic conditions affect our results."
    assert changed["after"] == "Macroeconomic conditions, including tariffs, affect our results."


def test_identical_sections_have_no_changes():
    text = "Risk A\n\nRisk B"
    assert risk_changes(text, text) == {"added": [], "removed": [], "changed": []}


def test_a_reworded_paragraph_is_a_change_and_an_unrelated_one_is_a_replacement():
    changes = risk_changes("Interest rates may rise.", "Interest rates may rise sharply.")
    assert changes["changed"] == [{"before": "Interest rates may rise.", "after": "Interest rates may rise sharply.",
                                   "ratio": 6 / 7}]
    assert changes["added"] == [] and changes["removed"] == []
    replaced = risk_changes("Our only factory sits on a flood plain.", "New tariffs could raise costs.")
    assert replaced["removed"] == ["Our only factory sits on a flood plain."]
    assert replaced["added"] == ["New tariffs could raise costs."] and replaced["changed"] == []
