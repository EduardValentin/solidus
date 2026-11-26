import asyncio
import re
from pathlib import Path

import pytest
from mcp import Client

from research_data.reports.tables.catalogue import TABLE_NAMES
from research_data.interfaces.mcp_server import build_server
from research_data.usecases.context_operations import ContextOperations
from research_data.usecases.report_tables import (
    AMBIGUOUS_SCALE, IN_A_STALE_TABLE, NOT_PLACED, OUT_OF_DATE, UNIT_IN_HEADING, UNREADABLE_SCALE, UNSUPPORTED)

REPO = Path(__file__).parents[3]
SKILLS = REPO / ".agents" / "skills"
AGENTS = REPO / ".claude" / "agents"
RESEARCH_SKILL = SKILLS / "stock-research"
WORD_LIMIT = 600
TOOL_PREFIX = "mcp__research-data__"
AGENT_NAMES = {"data-collector", "business-analyst", "management-analyst", "financial-analyst", "competitor-analyst",
               "call-analyst", "call-trend-analyst", "prose-reviewer", "fact-checker", "question-consolidator"}
ALLOWED_BUILT_IN_TOOLS = {"Read", "Write", "Edit", "Grep", "Glob", "WebSearch"}
WEB_SEARCHERS = {"business-analyst", "management-analyst", "competitor-analyst", "call-analyst"}
REMOVED = ("scripts/stock-research", "THESIS.md", "swor.md", "valuation.md", "market-expectations", "run_phase",
           "skill-python", "financials.json", "verdict.json", "projections.json", "cross-call-themes",
           "business-and-moat", "upsert_ticker", "update_index.py", "worker-return-contract")
AGENT_LIKE_NAME = re.compile(r"\b[a-z]+(?:-[a-z]+)*-(?:analyst|collector|reviewer|checker|consolidator)\b")
TABLE_MARKER = re.compile(r"<!--\s*table:\s*([a-z_]+)")
TABLE_LISTING = re.compile(r"\bT:\s*`?([a-z_]+)")
MARKDOWN_LINK = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")
QUOTED_IN_INSTRUCTION = re.compile(r"`([^`]+)`|\"([^\"]+)\"")
FINDINGS = (NOT_PLACED, OUT_OF_DATE, UNSUPPORTED, UNREADABLE_SCALE, AMBIGUOUS_SCALE, UNIT_IN_HEADING, IN_A_STALE_TABLE)
REFERENCE_MENTION = re.compile(r"\breferences/[\w.-]+\.md\b")


def front_matter(path) -> dict:
    lines = Path(path).read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    block = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        block.append(line)
    else:
        return {}
    fields, current = {}, None
    for line in block:
        item = re.match(r"\s*-\s+(.*)", line)
        if item and current is not None:
            fields.setdefault(current, []).append(unquoted(item.group(1)))
            continue
        field = re.match(r"([\w-]+):\s*(.*)", line)
        if field:
            current = field.group(1)
            if field.group(2):
                fields[current] = unquoted(field.group(2))
    return fields


def unquoted(value: str) -> str:
    value = value.strip()
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'" else value


def words(path) -> int:
    return len(Path(path).read_text().split())


def tools_of(path) -> list[str]:
    tools = front_matter(path).get("tools", [])
    if isinstance(tools, str):
        tools = tools.strip().removeprefix("[").removesuffix("]").split(",")
    return [tool.strip() for tool in tools if tool.strip()]


def markdown_files(*roots) -> list[Path]:
    return sorted(path for root in roots if root.exists() for path in root.rglob("*.md"))


def agent_files(directory=AGENTS) -> list[Path]:
    return sorted(directory.glob("*.md")) if directory.exists() else []


def disallowed_tools(directory, offered) -> list[str]:
    allowed = ALLOWED_BUILT_IN_TOOLS | {TOOL_PREFIX + name for name in offered}
    return [f"{path.name} lists {tool}" for path in agent_files(directory)
            for tool in tools_of(path) if tool not in allowed]


def dispatching_agents(directory) -> list[str]:
    return [path.name for path in agent_files(directory) if "Agent" in tools_of(path)]


def web_searchers_outside_the_list(directory) -> list[str]:
    return [path.name for path in agent_files(directory)
            if "WebSearch" in tools_of(path) and path.stem not in WEB_SEARCHERS]


def web_fetchers(directory) -> list[str]:
    return [path.name for path in agent_files(directory) if "WebFetch" in tools_of(path)]


def relative(path: Path) -> str:
    return str(path.relative_to(REPO))


def service_tool_names(context) -> set[str]:
    async def listing():
        async with Client(build_server(ContextOperations(context))) as client:
            return {tool.name for tool in (await client.list_tools()).tools}
    return asyncio.run(listing())


def test_front_matter_reads_scalars_and_flat_lists(tmp_path):
    sample = tmp_path / "sample.md"
    sample.write_text(
        '---\nname: data-collector\ndescription: "Collects: filings"\ntools:\n  - Read\n  - Write\n---\nbody\n---\n')
    assert front_matter(sample) == {"name": "data-collector", "description": "Collects: filings",
                                    "tools": ["Read", "Write"]}
    assert tools_of(sample) == ["Read", "Write"]
    sample.write_text("---\nname: x\ntools: Read, Write, mcp__research-data__read_data\n---\n")
    assert tools_of(sample) == ["Read", "Write", "mcp__research-data__read_data"]
    sample.write_text("no front matter\n")
    assert front_matter(sample) == {}


def test_every_skill_agent_and_reference_file_is_at_most_600_words():
    too_long = {relative(path): words(path) for path in markdown_files(SKILLS, AGENTS) if words(path) > WORD_LIMIT}
    assert not too_long, f"files over {WORD_LIMIT} words: {too_long}"


def test_the_ten_agents_exist_and_are_named_after_their_files():
    present = {path.stem for path in agent_files()}
    problems = [f".claude/agents/{name}.md is missing" for name in sorted(AGENT_NAMES - present)]
    problems += [f"{relative(path)} is not one of the ten agents" for path in agent_files()
                 if path.stem not in AGENT_NAMES]
    for path in agent_files():
        fields = front_matter(path)
        if fields.get("name") != path.stem:
            problems.append(f"{relative(path)} has name {fields.get('name')!r}, not {path.stem!r}")
        if not fields.get("description"):
            problems.append(f"{relative(path)} has no description")
        if not tools_of(path):
            problems.append(f"{relative(path)} lists no tools")
    assert not problems, "; ".join(problems)


def test_every_service_tool_an_agent_lists_exists(context_mini):
    problems = disallowed_tools(AGENTS, service_tool_names(context_mini))
    assert not problems, f"tools an agent may not hold: {problems}"


def test_no_agent_can_dispatch_another_agent():
    dispatchers = dispatching_agents(AGENTS)
    assert not dispatchers, f"agents that list the Agent tool: {dispatchers}"


def test_only_the_named_agents_may_search_the_web():
    searchers, fetchers = web_searchers_outside_the_list(AGENTS), web_fetchers(AGENTS)
    assert not searchers, f"agents that may not list WebSearch: {searchers}"
    assert not fetchers, f"agents that may not list WebFetch: {fetchers}"


def test_every_table_a_reference_file_names_can_be_built():
    unknown = {}
    for path in markdown_files(RESEARCH_SKILL / "references"):
        text = path.read_text()
        names = set(TABLE_MARKER.findall(text)) | set(TABLE_LISTING.findall(text))
        missing = sorted(names - set(TABLE_NAMES))
        if missing:
            unknown[relative(path)] = missing
    assert not unknown, f"tables the service does not build: {unknown}"


def test_every_file_the_skill_or_an_agent_points_to_exists():
    broken = {}
    for path in markdown_files(SKILLS, AGENTS):
        text = path.read_text()
        targets = set(MARKDOWN_LINK.findall(text)) | set(REFERENCE_MENTION.findall(text))
        missing = sorted(target for target in targets
                         if not (path.parent / target).exists() and not (RESEARCH_SKILL / target).exists())
        if missing:
            broken[relative(path)] = missing
    assert not broken, f"files that do not exist: {broken}"


def test_every_agent_a_reference_file_names_is_one_of_the_ten():
    unknown = {}
    for path in markdown_files(RESEARCH_SKILL / "references"):
        named = set(AGENT_LIKE_NAME.findall(path.read_text())) - AGENT_NAMES
        if named:
            unknown[relative(path)] = sorted(named)
    assert not unknown, f"agents that do not exist: {unknown}"


def test_every_agent_the_skill_dispatches_exists():
    skill = RESEARCH_SKILL / "SKILL.md"
    named = set(AGENT_LIKE_NAME.findall(skill.read_text())) if skill.exists() else set()
    assert named == AGENT_NAMES, (
        f"{relative(skill)} does not name {sorted(AGENT_NAMES - named)}; names unknown {sorted(named - AGENT_NAMES)}")


def test_the_claude_skill_links_resolve():
    broken = []
    for skill in sorted(path for path in SKILLS.iterdir() if path.is_dir()):
        link = REPO / ".claude" / "skills" / skill.name
        if not link.is_symlink() or link.resolve() != skill.resolve():
            broken.append(relative(link))
    assert not broken, f"links that are not symlinks to their skill: {broken}"


def test_every_finding_of_check_report_has_an_instruction():
    text = (RESEARCH_SKILL / "references" / "check-findings.md").read_text()
    quoted = [part.strip() for match in QUOTED_IN_INSTRUCTION.findall(text) for group in match
              for part in group.split("…") if len(part.strip()) >= 8]
    singles = [part for part in quoted if " " in part and sum(part in finding for finding in FINDINGS) == 1]
    uncovered = [finding for finding in FINDINGS if not any(part in finding for part in singles)]
    assert not uncovered, f"findings without an instruction in check-findings.md: {uncovered}"


def test_nothing_refers_to_what_was_removed():
    found = {}
    for path in markdown_files(SKILLS, AGENTS):
        text = path.read_text()
        present = [name for name in REMOVED if name in text]
        if present:
            found[relative(path)] = present
    assert not found, f"references to removed names: {found}"


OFFERED = {"read_data", "collect_company"}


def write_agent(directory, name, tools):
    directory.mkdir(exist_ok=True)
    (directory / f"{name}.md").write_text(f"---\nname: {name}\ndescription: test\ntools: {tools}\n---\nbody\n")


def test_front_matter_reads_a_flow_style_list(tmp_path):
    write_agent(tmp_path, "x", "[Read, Agent]")
    assert tools_of(tmp_path / "x.md") == ["Read", "Agent"]


@pytest.mark.parametrize("entry", [
    "mcp__research-data__nope", "mcp__research_data__read_data", "mcp__research-data", "mcp__research-data__*",
    "Agent", "Agent(x)", "Task", "WebFetch", "Bash"])
def test_the_allow_list_reports_every_entry_that_is_not_allowed(tmp_path, entry):
    write_agent(tmp_path, "data-collector", f"Read, {entry}")
    problems = disallowed_tools(tmp_path, OFFERED)
    assert len(problems) == 1 and "data-collector.md" in problems[0] and entry in problems[0]


def test_a_flow_style_list_cannot_hide_an_entry(tmp_path):
    write_agent(tmp_path, "data-collector", "[Read, Agent]")
    assert dispatching_agents(tmp_path) == ["data-collector.md"]
    assert len(disallowed_tools(tmp_path, OFFERED)) == 1


def test_a_fifth_agent_with_web_search_is_reported(tmp_path):
    write_agent(tmp_path, "fact-checker", "Read, WebSearch")
    write_agent(tmp_path, "call-analyst", "Read, WebSearch")
    assert web_searchers_outside_the_list(tmp_path) == ["fact-checker.md"]


def test_web_fetch_is_reported_for_every_agent(tmp_path):
    write_agent(tmp_path, "call-analyst", "[Read, WebFetch]")
    assert web_fetchers(tmp_path) == ["call-analyst.md"]


def test_a_correct_agent_file_passes_all_three_guards(tmp_path):
    write_agent(tmp_path, "call-analyst", "Read, Write, Edit, Grep, Glob, WebSearch, mcp__research-data__read_data")
    assert disallowed_tools(tmp_path, OFFERED) == []
    assert dispatching_agents(tmp_path) == []
    assert web_searchers_outside_the_list(tmp_path) == []
    assert web_fetchers(tmp_path) == []
