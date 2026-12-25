import re
from collections.abc import Collection
from pathlib import Path
from typing import get_args

from solidus.runs.ports.facade import AgentDefinition, BadAgentDefinition, Effort, Tier, UnknownAgent

FRONT_MATTER = re.compile(r"\A---\n(.*?)^---\n\n?(.*)\Z", re.M | re.S)
INCLUDE_LINE = re.compile(r"^@include shared/([\w-]+)\.md[ \t]*(?:\n|\Z)", re.M)
AT_LINE = re.compile(r"^[ \t]*@.*$", re.M)


class DefinitionFiles:
    """Agent definitions, one Markdown file each; the files under shared/ are only included."""

    def __init__(self, directory: Path, tools: Collection[str]) -> None:
        self._directory = directory
        self._tools = frozenset(tools)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(path.stem for path in self._directory.glob("*.md")))

    def get(self, name: str) -> AgentDefinition:
        if name not in self.names():
            raise UnknownAgent(name, self.names())
        file = f"{name}.md"
        fields, body, reasons = self._parts(self._directory / file)
        tools = tuple(tool.strip() for tool in fields.get("tools", "").split(",") if tool.strip())
        if fields.get("name") != name:
            reasons.append(f"name must be {name}")
        reasons += [f"tool {tool} is not a tool of the service" for tool in tools if tool not in self._tools]
        for field, choices in (("tier", get_args(Tier)), ("effort", get_args(Effort))):
            if fields.get(field) not in choices:
                reasons.append(f"{field} must be one of {', '.join(choices)}")
        if fields.get("web_search") not in ("true", "false"):
            reasons.append("web_search must be true or false")
        instructions = self._with_includes(body, reasons)
        if reasons:
            raise BadAgentDefinition([f"{file}: {reason}" for reason in reasons])
        return AgentDefinition(name, fields.get("description", ""), instructions, tools, fields["tier"],
                               fields["effort"], fields["web_search"] == "true")

    def _parts(self, path: Path) -> tuple[dict[str, str], str, list[str]]:
        text = path.read_text(encoding="utf-8")
        found = FRONT_MATTER.match(text)
        block, body = found.groups() if found else ("", text)
        fields, reasons = {}, []
        for line in block.splitlines():
            key, colon, value = line.partition(":")
            if colon and re.fullmatch(r"[\w-]+", key):
                fields[key] = value.strip()
            else:
                reasons.append(f"front matter line '{line.strip()}' must read 'key: value'")
        return fields, body, reasons

    def _with_includes(self, body: str, reasons: list[str]) -> str:
        def included(line: re.Match) -> str:
            shared = f"shared/{line.group(1)}.md"
            path = self._directory / shared
            if not path.is_file():
                reasons.append(f"includes {shared}, which does not exist")
                return ""
            text = path.read_text(encoding="utf-8")
            if AT_LINE.search(text):
                reasons.append(f"{shared} holds an include, and a shared file may not")
            return text if text.endswith("\n") else f"{text}\n"

        reasons += [f"line '{line.strip()}' must read '@include shared/<file>.md' or not start with @"
                    for line in AT_LINE.findall(body) if not INCLUDE_LINE.fullmatch(line)]
        return INCLUDE_LINE.sub(included, body)
