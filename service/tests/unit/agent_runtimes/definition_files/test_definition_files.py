import pytest

from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.runs.ports.facade import AgentDefinition, BadAgentDefinition, UnknownAgent

TOOLS = frozenset({"read_data", "collect_company"})
CORRECT = {
    "name": "reader", "description": "Reads figures", "tools": "read_data, collect_company",
    "tier": "small", "effort": "low", "web_search": "false",
}


def write(directory, fields=None, body="You read figures.\n", name="reader"):
    lines = "".join(f"{key}: {value}\n" for key, value in {**CORRECT, **(fields or {})}.items())
    (directory / f"{name}.md").write_text(f"---\n{lines}---\n\n{body}")


def share(directory, name, text):
    (directory / "shared").mkdir(exist_ok=True)
    (directory / "shared" / f"{name}.md").write_text(text)


def refusals(directory, name="reader"):
    with pytest.raises(BadAgentDefinition) as refused:
        DefinitionFiles(directory, TOOLS).get(name)
    return refused.value.reasons


def test_a_definition_is_read_with_its_tier_effort_and_tools(tmp_path):
    write(tmp_path, {"web_search": "true", "tier": "large", "effort": "high"})

    assert DefinitionFiles(tmp_path, TOOLS).get("reader") == AgentDefinition(
        "reader", "Reads figures", "You read figures.\n", ("read_data", "collect_company"), "large", "high", True)


def test_a_definition_naming_an_unknown_tool_is_refused(tmp_path):
    write(tmp_path, {"tools": "read_data, shell"})

    assert refusals(tmp_path) == ("reader.md: tool shell is not a tool of the service",)


def test_every_reason_is_listed_at_once(tmp_path):
    write(tmp_path, {"name": "other", "tools": "shell", "tier": "huge", "effort": "max", "web_search": "yes"},
          "@include shared/gone.md\n")

    assert refusals(tmp_path) == (
        "reader.md: name must be reader",
        "reader.md: tool shell is not a tool of the service",
        "reader.md: tier must be one of small, medium, large",
        "reader.md: effort must be one of low, medium, high",
        "reader.md: web_search must be true or false",
        "reader.md: includes shared/gone.md, which does not exist",
    )


def test_a_front_matter_line_that_is_no_field_is_refused(tmp_path):
    (tmp_path / "reader.md").write_text(
        "---\nname: reader\ntools:\n  - read_data\ntier: small\neffort: low\nweb_search: false\n---\nbody\n")

    assert refusals(tmp_path) == ("reader.md: front matter line '- read_data' must read 'key: value'",)


def test_an_included_file_replaces_its_line(tmp_path):
    share(tmp_path, "rules", "Cite every figure.\nName every gap.\n")
    write(tmp_path, body="First.\n@include shared/rules.md\nLast.\n")

    assert DefinitionFiles(tmp_path, TOOLS).get("reader").instructions == (
        "First.\nCite every figure.\nName every gap.\nLast.\n")


def test_an_include_of_a_missing_file_is_refused_and_named(tmp_path):
    write(tmp_path, body="@include shared/gone.md\n")

    assert refusals(tmp_path) == ("reader.md: includes shared/gone.md, which does not exist",)


@pytest.mark.parametrize("line", [
    "@include shared/rules", "@include  shared/rules.md", "  @include shared/rules.md", "@includes shared/rules.md",
    "@Include shared/rules.md", "@include shared/rules.md now", "@inlcude shared/rules.md",
])
def test_a_mistyped_include_line_is_refused(tmp_path, line):
    share(tmp_path, "rules", "Rules.\n")
    write(tmp_path, body=f"First.\n{line}\nLast.\n")

    assert refusals(tmp_path) == (
        f"reader.md: line '{line.strip()}' must read '@include shared/<file>.md' or not start with @",)


def test_a_shared_file_holding_an_include_is_refused(tmp_path):
    share(tmp_path, "inner", "Inner.\n")
    share(tmp_path, "outer", "@include shared/inner.md\n")
    write(tmp_path, body="@include shared/outer.md\n")

    assert refusals(tmp_path) == ("reader.md: shared/outer.md holds an include, and a shared file may not",)


def test_a_shared_file_is_not_an_agent(tmp_path):
    share(tmp_path, "rules", "Cite every figure.\n")
    write(tmp_path)
    definitions = DefinitionFiles(tmp_path, TOOLS)

    assert definitions.names() == ("reader",)
    with pytest.raises(UnknownAgent, match="shared/rules is not an agent; use one of reader"):
        definitions.get("shared/rules")
