import asyncio
import re
from collections import Counter
from pathlib import Path

import pytest
from mcp import Client

from solidus.kernel.facade import TABLE_NAMES
from fakes import operations_with, tool_server
from fakes.tool_scopes import AN_AGENTS_OWN, OWNERS_OWN, WRITES
from solidus.collection.usecases.service import ContextOperations
from solidus.agent_runtimes.definition_files.facade import DefinitionFiles
from solidus.interfaces.wire.facade import tool_names
from solidus.runs.ports.facade import AgentDefinition
from solidus.research_items.usecases.facade import EXCLUDED_PHRASES, section_entry, SECTIONS, STANDARD_JUDGMENTS

RETIRED_WITH_THE_GIT_FLOW = {"place_tables", "check_report", "update_index"}
REPO = Path(__file__).parents[4]
SKILLS = REPO / ".agents" / "skills"
AGENTS = REPO / ".claude" / "agents"
SERVICE_AGENTS = REPO / "service" / "agents"
SERVICE_AGENT_NAMES = {"data-collector", "kpi-reader", "company-assistant",
                       "business-analyst", "competitor-analyst", "management-analyst", "call-analyst",
                       "call-trend-analyst", "judgment-analyst",
                       "prose-reviewer", "fact-checker"}
REVIEWERS = ("prose-reviewer", "fact-checker")
ASSISTANT_WRITING_TOOLS = frozenset({"start_run", "save_panel", "replace_panel", "remove_panel", "define_kpi",
                                     "record_kpi_value"})
TOOL_LIMIT = 12
MAY_LIST_MORE_THAN_TWELVE_TOOLS = frozenset({"company-assistant"})
SERVICE_WEB_SEARCHERS = frozenset({"business-analyst", "management-analyst", "call-analyst"})
BUILT_IN_OR_PREFIXED_TOOL = re.compile(r"[A-Z]|mcp__")
GIT_FLOW_NAME = re.compile(
    r"tickers/|\.raw/|\bplace_tables\b|\bcheck_report\b|\bsubjects?\b|\bgit\b|\bcommit(?:s|ted|ting)?\b"
    r"|\bbranch(?:es|ed|ing)?\b|\b(?:claude|fable|opus|sonnet|haiku)\b", re.IGNORECASE)
RESEARCH_SKILL = SKILLS / "stock-research"
VERDICT_SKILL = SKILLS / "stock-verdict"
SKILL_FOLDERS = (RESEARCH_SKILL, VERDICT_SKILL)
WORD_LIMIT = 600
TOOL_PREFIX = "mcp__research-data__"
RESEARCH_AGENTS = {"data-collector", "business-analyst", "management-analyst", "financial-analyst", "competitor-analyst",
                   "call-analyst", "call-trend-analyst", "prose-reviewer", "fact-checker"}
VERDICT_AGENTS = {"projection-analyst", "verdict-analyst", "prose-reviewer", "fact-checker"}
AGENT_NAMES = RESEARCH_AGENTS | VERDICT_AGENTS
CLAUDE_CODE_AGENTS = {"projection-analyst", "verdict-analyst"}
NEW_AGENTS = VERDICT_AGENTS - RESEARCH_AGENTS
VERDICT_PRINCIPLES = (
    "We focus on fundamentals, not on short-term events.",
    "We do not gamble. We invest based on company fundamentals.",
    "Company fundamentals are the only thing that matters in the investing decision.",
    "The management team is as important as the fundamentals. A good company with a bad management team is uninvestable.",
    "We make no assumptions from technicals or price. Assumptions and judgments rest on long-term fundamentals, "
    "management competence and business facts.")
ALLOWED_BUILT_IN_TOOLS = {"Read", "Write", "Edit", "Grep", "Glob"}
REMOVED = ("scripts/stock-research", "THESIS.md", "swor.md", "valuation.md", "market-expectations", "run_phase",
           "skill-python", "financials.json", "verdict.json", "projections.json", "cross-call-themes",
           "business-and-moat", "upsert_ticker", "update_index.py", "worker-return-contract")
AGENT_LIKE_NAME = re.compile(r"\b[a-z]+(?:-[a-z]+)*-(?:analyst|collector|reviewer|checker|consolidator)\b")
TABLE_MARKER = re.compile(r"<!--\s*table:\s*([a-z_]+)")
TABLE_LISTING = re.compile(r"\bT:\s*`?([a-z_]+)")
MARKDOWN_LINK = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")
REFERENCE_MENTION = re.compile(r"\breferences/[\w.-]+\.md\b")
FULL_PATH_MENTION = re.compile(r"\.agents/skills/[\w./-]+\.md\b")
RETURNED_LINE_NAME = re.compile(r"`([A-Z][\w ]*:)`")
BRIEF_ROW = re.compile(r"^\| `([^`]+)` \|", re.M)
WRITTEN_SECTIONS = re.compile(r"^Sections you write: (.+)$", re.M)
INCLUDE_TARGET = re.compile(r"^@include[ \t]+(\S+)", re.M)
BACKTICKED_SNAKE_CASE = re.compile(r"`([a-z]+(?:_[a-z]+)+)`")
FIELD_NAMES_A_SKILL_MAY_QUOTE = frozenset({"status_label", "estimate_note", "follow_up_to"})
VERDICT_READERS = (VERDICT_SKILL / "SKILL.md", VERDICT_SKILL / "references" / "settling-assumptions.md")
VERDICT_WRITERS = ("projection-analyst", "verdict-analyst")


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


def web_searchers(directory) -> list[str]:
    return [path.name for path in agent_files(directory) if "WebSearch" in tools_of(path)]


def web_fetchers(directory) -> list[str]:
    return [path.name for path in agent_files(directory) if "WebFetch" in tools_of(path)]


def reference_files() -> list[Path]:
    return markdown_files(*(skill / "references" for skill in SKILL_FOLDERS))


def folders_a_pointer_may_resolve_in(path: Path) -> list[Path]:
    own = [skill for skill in SKILL_FOLDERS if skill in path.parents]
    return [path.parent, *(own or SKILL_FOLDERS), REPO]


def pointers_of(text: str) -> set[str]:
    return (set(MARKDOWN_LINK.findall(text)) | set(FULL_PATH_MENTION.findall(text))
            | set(REFERENCE_MENTION.findall(FULL_PATH_MENTION.sub("", text))))


def collapsed(text: str) -> str:
    return " ".join(text.split())


def anti_goal_words_in(path: Path) -> list[str]:
    text = path.read_text().lower()
    return [word for word in EXCLUDED_PHRASES if word.lower() in text]


def verdict_files(agents_directory=AGENTS) -> list[Path]:
    new_agents = [agents_directory / f"{name}.md" for name in sorted(NEW_AGENTS)]
    return [*markdown_files(VERDICT_SKILL), *(path for path in new_agents if path.exists())]


def section_of(path: Path, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", path.read_text(), re.M | re.S)
    return match.group(1) if match else ""


def names_in(text: str, name: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(name)}", text) is not None


def lines_read_but_not_returned(readers, agent_paths) -> list[str]:
    returned = "\n".join(section_of(path, "Return") for path in agent_paths)
    read = {name for path in readers for name in RETURNED_LINE_NAME.findall(path.read_text())}
    return sorted(name for name in read if not names_in(returned, name))


def service_definitions() -> list[AgentDefinition]:
    files = DefinitionFiles(SERVICE_AGENTS, tool_names())
    return [files.get(name) for name in files.names()]


def relative(path: Path) -> str:
    return str(path.relative_to(REPO))


def service_tool_names(context) -> set[str]:
    async def listing():
        async with Client(tool_server(operations_with(collection=ContextOperations(context)))) as client:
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


def test_the_two_claude_code_agents_exist_and_are_named_after_their_files():
    present = {path.stem for path in agent_files()}
    problems = [f".claude/agents/{name}.md is missing" for name in sorted(CLAUDE_CODE_AGENTS - present)]
    problems += [f"{relative(path)} is not one of the two agents" for path in agent_files()
                 if path.stem not in CLAUDE_CODE_AGENTS]
    for path in agent_files():
        fields = front_matter(path)
        if fields.get("name") != path.stem:
            problems.append(f"{relative(path)} has name {fields.get('name')!r}, not {path.stem!r}")
        if not fields.get("description"):
            problems.append(f"{relative(path)} has no description")
        if not tools_of(path):
            problems.append(f"{relative(path)} lists no tools")
    assert not problems, "; ".join(problems)


def test_the_service_agents_are_the_fixed_list():
    assert set(DefinitionFiles(SERVICE_AGENTS, tool_names()).names()) == SERVICE_AGENT_NAMES


def test_every_include_names_a_shared_file_that_exists():
    missing = [f"{relative(path)} includes {target}" for path in agent_files(SERVICE_AGENTS)
               for target in INCLUDE_TARGET.findall(path.read_text())
               if not (target.startswith("shared/") and (SERVICE_AGENTS / target).is_file())]
    assert not missing, f"includes of no shared file: {missing}"


def test_every_definition_is_read_by_the_reader_without_a_refusal():
    assert [definition.name for definition in service_definitions()] == sorted(SERVICE_AGENT_NAMES)


def test_the_assistant_writes_only_its_allowed_tools():
    tools = set(DefinitionFiles(SERVICE_AGENTS, tool_names()).get("company-assistant").tools)
    writing = tools & (set(WRITES) | OWNERS_OWN)
    assert writing <= ASSISTANT_WRITING_TOOLS, f"writing tools the assistant may not hold: {writing}"


def test_the_assistant_has_the_panel_and_kpi_tools_and_no_research_write():
    tools = set(DefinitionFiles(SERVICE_AGENTS, tool_names()).get("company-assistant").tools)
    assert {"save_panel", "replace_panel", "remove_panel", "company_layout", "define_kpi", "record_kpi_value",
            "list_kpis"} <= tools
    assert not tools & {"save_section", "save_judgment", "confirm_judgment"}


def test_a_reviewer_writes_nothing_but_its_findings():
    files = DefinitionFiles(SERVICE_AGENTS, tool_names())
    writing = {name: set(files.get(name).tools) & (set(WRITES) | OWNERS_OWN | AN_AGENTS_OWN) for name in REVIEWERS}
    assert writing == dict.fromkeys(REVIEWERS, {"report_findings"})


def test_every_file_under_service_agents_is_at_most_600_words():
    too_long = {relative(path): words(path) for path in markdown_files(SERVICE_AGENTS) if words(path) > WORD_LIMIT}
    assert not too_long, f"files over {WORD_LIMIT} words: {too_long}"


def test_no_definition_lists_more_than_twelve_tools():
    over = {definition.name: len(definition.tools) for definition in service_definitions()
            if len(definition.tools) > TOOL_LIMIT and definition.name not in MAY_LIST_MORE_THAN_TWELVE_TOOLS}
    assert not over, f"definitions with more than {TOOL_LIMIT} tools: {over}"


def test_only_the_collector_lists_read_data():
    others = [definition.name for definition in service_definitions()
              if "read_data" in definition.tools and definition.name != "data-collector"]
    assert not others, f"definitions that may not list read_data: {others}"


def test_no_definition_lists_a_built_in_or_prefixed_tool():
    listed = [f"{definition.name} lists {tool}" for definition in service_definitions()
              for tool in definition.tools if BUILT_IN_OR_PREFIXED_TOOL.match(tool)]
    assert not listed, f"tools that are not service tools: {listed}"


def test_only_the_three_named_agents_search_the_web():
    others = [definition.name for definition in service_definitions()
              if definition.web_search and definition.name not in SERVICE_WEB_SEARCHERS]
    assert not others, f"definitions that may not search the web: {others}"


def test_no_definition_names_what_the_git_flow_used():
    found = {relative(path): names for path in markdown_files(SERVICE_AGENTS)
             if (names := GIT_FLOW_NAME.findall(path.read_text()))}
    assert not found, f"names of the git-based flow or of a model: {found}"


def briefed_keys(name: str) -> set[str]:
    return set(BRIEF_ROW.findall((SERVICE_AGENTS / "shared" / name).read_text()))


def test_every_section_key_but_the_verdict_has_a_brief():
    wanted = {entry.key for entry in SECTIONS if entry.key != "verdict"} | {"calls/<quarter>"}
    assert briefed_keys("section-briefs.md") == wanted


def test_the_section_briefs_state_the_word_limits_of_the_catalogue():
    limits = {entry.key: entry.word_limit for entry in SECTIONS if entry.key != "verdict"}
    usual = Counter(limits.values()).most_common(1)[0][0]
    others = {key: limit for key, limit in limits.items() if limit != usual}
    others["calls/<quarter>"] = section_entry("calls/FY2026Q1").word_limit
    text = (SERVICE_AGENTS / "shared" / "section-briefs.md").read_text()
    assert f"at most {usual} words" in text
    assert {key: int(limit) for limit, key in re.findall(r"(\d+) for `([^`]+)`", text)} == others


def test_every_section_key_but_the_verdict_has_exactly_one_writer():
    writers = Counter(key.strip() for path in agent_files(SERVICE_AGENTS)
                      for keys in WRITTEN_SECTIONS.findall(path.read_text()) for key in keys.split(","))
    wanted = {entry.key for entry in SECTIONS if entry.key != "verdict"} | {"calls/<quarter>"}
    assert writers == dict.fromkeys(wanted, 1)


def test_every_standard_judgment_has_a_brief():
    assert briefed_keys("judgment-briefs.md") == {entry.key for entry in STANDARD_JUDGMENTS}


def test_every_service_tool_an_agent_lists_exists(context_mini):
    problems = disallowed_tools(AGENTS, service_tool_names(context_mini) | RETIRED_WITH_THE_GIT_FLOW)
    assert not problems, f"tools an agent may not hold: {problems}"


def test_the_retired_tools_are_no_longer_offered(context_mini):
    assert not RETIRED_WITH_THE_GIT_FLOW & service_tool_names(context_mini)


def test_no_agent_can_dispatch_another_agent():
    dispatchers = dispatching_agents(AGENTS)
    assert not dispatchers, f"agents that list the Agent tool: {dispatchers}"


def test_no_claude_code_agent_may_search_or_fetch_the_web():
    searchers, fetchers = web_searchers(AGENTS), web_fetchers(AGENTS)
    assert not searchers, f"agents that may not list WebSearch: {searchers}"
    assert not fetchers, f"agents that may not list WebFetch: {fetchers}"


def test_every_table_a_reference_file_names_can_be_built():
    unknown = {}
    for path in reference_files():
        text = path.read_text()
        names = set(TABLE_MARKER.findall(text)) | set(TABLE_LISTING.findall(text))
        missing = sorted(names - set(TABLE_NAMES))
        if missing:
            unknown[relative(path)] = missing
    assert not unknown, f"tables the service does not build: {unknown}"


def test_every_file_the_skill_or_an_agent_points_to_exists():
    broken = {}
    for path in markdown_files(SKILLS, AGENTS, SERVICE_AGENTS):
        text = path.read_text()
        folders = folders_a_pointer_may_resolve_in(path)
        missing = sorted(target for target in pointers_of(text)
                         if not any((folder / target).exists() for folder in folders))
        if missing:
            broken[relative(path)] = missing
    assert not broken, f"files that do not exist: {broken}"


def test_every_agent_a_reference_file_names_belongs_to_its_skill():
    unknown = {}
    for skill, agents in ((RESEARCH_SKILL, RESEARCH_AGENTS), (VERDICT_SKILL, VERDICT_AGENTS)):
        for path in markdown_files(skill / "references"):
            named = set(AGENT_LIKE_NAME.findall(path.read_text())) - agents
            if named:
                unknown[relative(path)] = sorted(named)
    assert not unknown, f"agents that do not exist: {unknown}"


def test_every_agent_the_verdict_skill_dispatches_exists():
    named = set(AGENT_LIKE_NAME.findall((VERDICT_SKILL / "SKILL.md").read_text()))
    assert NEW_AGENTS <= named <= VERDICT_AGENTS, f"the verdict skill names {sorted(named)}"


def test_the_research_skill_names_no_agent():
    text = (RESEARCH_SKILL / "SKILL.md").read_text()
    named = set(AGENT_LIKE_NAME.findall(text)) | {name for name in SERVICE_AGENT_NAMES if name in text}
    assert not named, f"the research skill names agents: {sorted(named)}"


def test_the_research_skill_names_only_tools_the_service_has(context_mini):
    quoted = set(BACKTICKED_SNAKE_CASE.findall((RESEARCH_SKILL / "SKILL.md").read_text()))
    unknown = quoted - service_tool_names(context_mini) - FIELD_NAMES_A_SKILL_MAY_QUOTE
    assert not unknown, f"neither a served tool nor a known field: {sorted(unknown)}"


def test_the_verdict_skill_opens_with_the_owners_principles():
    skill = VERDICT_SKILL / "SKILL.md"
    assert skill.exists(), f"{relative(skill)} is missing"
    text = collapsed(skill.read_text())
    absent = [sentence for sentence in VERDICT_PRINCIPLES if sentence not in text]
    assert not absent, f"{relative(skill)} lacks the principles: {absent}"


def test_no_verdict_file_names_what_the_anti_goals_exclude():
    found = {relative(path): anti_goal_words_in(path) for path in verdict_files() if anti_goal_words_in(path)}
    assert not found, f"words the anti-goals exclude: {found}"


def test_the_anti_goal_check_catches_a_word_whatever_its_case(tmp_path):
    sample = tmp_path / "sample.md"
    sample.write_text("A Margin of Safety and a clean line.\n")
    assert anti_goal_words_in(sample) == ["margin of safety"]
    sample.write_text("A clean line.\n")
    assert anti_goal_words_in(sample) == []


def test_the_anti_goal_check_reads_an_existing_new_agent_file(tmp_path):
    write_agent(tmp_path, "verdict-analyst", "Read")
    (tmp_path / "verdict-analyst.md").write_text("---\nname: verdict-analyst\n---\nHigh conviction.\n")
    files = verdict_files(tmp_path)
    assert tmp_path / "verdict-analyst.md" in files
    assert tmp_path / "projection-analyst.md" not in files
    assert [anti_goal_words_in(path) for path in files if path.parent == tmp_path] == [["conviction"]]


def test_every_line_the_verdict_skill_reads_from_an_agent_is_one_it_returns():
    writers = [AGENTS / f"{name}.md" for name in VERDICT_WRITERS]
    missing = lines_read_but_not_returned(VERDICT_READERS, writers)
    assert not missing, f"lines the verdict skill reads that no analyst returns: {missing}"
    handed = section_of(AGENTS / "projection-analyst.md", "What you are handed")
    assert names_in(handed, "`Settled:`") and names_in(handed, "`Settled: as stored`"), \
        "projection-analyst.md does not say what it does with the Settled: lines it is handed"


def test_a_line_read_but_not_returned_is_reported(tmp_path):
    reader, agent = tmp_path / "SKILL.md", tmp_path / "agent.md"
    reader.write_text("Print the `Lens:` and `Verdict:` lines, and `lowercase:` is no line.\n")
    agent.write_text("## Return\n\n    Lens: <lens>\n\n## Never\n\n- Never return `Verdict:`.\n")
    assert lines_read_but_not_returned([reader], [agent]) == ["Verdict:"]
    agent.write_text("## Return\n\n    Lens: <lens>\n    Verdict: <verdict>\n")
    assert lines_read_but_not_returned([reader], [agent]) == []


def test_a_pointer_may_cross_to_the_other_skill_only_by_its_full_path(tmp_path):
    text = "See references/review.md and .agents/skills/stock-research/references/review.md and [x](a/b.md)."
    assert pointers_of(text) == {"references/review.md", ".agents/skills/stock-research/references/review.md", "a/b.md"}
    verdict_file = VERDICT_SKILL / "SKILL.md"
    assert folders_a_pointer_may_resolve_in(verdict_file) == [VERDICT_SKILL, VERDICT_SKILL, REPO]
    assert RESEARCH_SKILL not in folders_a_pointer_may_resolve_in(verdict_file)
    assert RESEARCH_SKILL in folders_a_pointer_may_resolve_in(AGENTS / "x.md")


def test_the_claude_skill_links_resolve():
    broken = []
    for skill in sorted(path for path in SKILLS.iterdir() if path.is_dir()):
        link = REPO / ".claude" / "skills" / skill.name
        if not link.is_symlink() or link.resolve() != skill.resolve():
            broken.append(relative(link))
    assert not broken, f"links that are not symlinks to their skill: {broken}"


def test_nothing_refers_to_what_was_removed():
    found = {}
    for path in markdown_files(SKILLS, AGENTS, SERVICE_AGENTS):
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


def test_web_search_is_reported_for_every_agent(tmp_path):
    write_agent(tmp_path, "fact-checker", "Read, WebSearch")
    assert web_searchers(tmp_path) == ["fact-checker.md"]


def test_web_fetch_is_reported_for_every_agent(tmp_path):
    write_agent(tmp_path, "call-analyst", "[Read, WebFetch]")
    assert web_fetchers(tmp_path) == ["call-analyst.md"]


def test_a_correct_agent_file_passes_all_three_guards(tmp_path):
    write_agent(tmp_path, "call-analyst", "Read, Write, Edit, Grep, Glob, mcp__research-data__read_data")
    assert disallowed_tools(tmp_path, OFFERED) == []
    assert dispatching_agents(tmp_path) == []
    assert web_searchers(tmp_path) == []
    assert web_fetchers(tmp_path) == []


def test_the_collector_names_no_subject_file_or_git_step():
    path = SERVICE_AGENTS / "data-collector.md"
    text = path.read_text().lower()
    words = r"\b(subject|files?|git|commit\w*|branch\w*)\b|\.agents|\.md\b"
    assert [match.group(0) for match in re.finditer(words, text)] == []
    definition = DefinitionFiles(SERVICE_AGENTS, tool_names()).get("data-collector")
    assert set(definition.tools) == {"read_statement_as_filed", "propose_mapping", "declare_not_reported",
                                     "propose_breakdown", "declare_no_breakdown", "read_data", "list_figures"}
    assert (definition.tier, definition.effort, definition.web_search) == ("small", "low", False)


READS_AND_SAVES_SECTIONS = ("read_research", "read_research_item", "save_section", "list_figures", "resolve_figure",
                            "read_table", "list_documents", "search_documents", "read_document")
WEB_WRITER = (*READS_AND_SAVES_SECTIONS, "record_text_figure", "save_web_document", "explain_figure")


@pytest.mark.parametrize(("name", "tools", "tier", "effort", "web_search"), [
    ("business-analyst", WEB_WRITER, "medium", "medium", True),
    ("management-analyst", WEB_WRITER, "medium", "medium", True),
    ("call-analyst", WEB_WRITER, "medium", "medium", True),
    ("competitor-analyst", (*READS_AND_SAVES_SECTIONS, "search_companies", "add_peer", "explain_figure"),
     "medium", "medium", False),
    ("call-trend-analyst", (*READS_AND_SAVES_SECTIONS, "record_text_figure", "explain_figure"),
     "medium", "medium", False),
    ("judgment-analyst", ("read_research", "read_research_item", "save_judgment", "confirm_judgment", "list_figures",
                          "resolve_figure", "read_table", "read_statement_as_filed", "explain_figure",
                          "search_documents", "read_document", "panel_data"), "large", "high", False),
    ("prose-reviewer", ("read_research", "read_research_item", "report_findings"), "medium", "medium", False),
    ("fact-checker", ("read_research", "read_research_item", "list_figures", "resolve_figure", "read_table",
                      "read_statement_as_filed", "list_documents", "search_documents", "read_document",
                      "report_findings"), "medium", "medium", False),
])
def test_a_research_agent_has_exactly_its_tools_tier_effort_and_web_search(name, tools, tier, effort, web_search):
    definition = DefinitionFiles(SERVICE_AGENTS, tool_names()).get(name)
    assert sorted(definition.tools) == sorted(tools)
    assert (definition.tier, definition.effort, definition.web_search) == (tier, effort, web_search)


def test_the_kpi_reader_has_only_its_five_tools_on_the_small_tier():
    definition = DefinitionFiles(SERVICE_AGENTS, tool_names()).get("kpi-reader")
    assert set(definition.tools) == {"list_kpis", "list_documents", "search_documents", "read_document",
                                     "record_kpi_value"}
    assert (definition.tier, definition.effort, definition.web_search) == ("small", "low", False)


def test_the_assistant_names_figures_by_their_labels():
    text = " ".join((SERVICE_AGENTS / "company-assistant.md").read_text().split())
    assert "Name a figure by its label" in text
    assert "never by an internal name or an address" in text
