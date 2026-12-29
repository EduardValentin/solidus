import re
import subprocess
from fnmatch import fnmatchcase
from os.path import normpath
from pathlib import Path

from fakes.tool_scopes import OWNERS_OWN
from solidus.interfaces.wire.facade import tool_names

REPO = Path(__file__).parents[4]
MANUAL = REPO / "docs" / "development.md"
DOCUMENTS = (REPO / "AGENTS.md", REPO / "README.md", *sorted((REPO / "docs").rglob("*.md")))
WORD_LIMIT = 3500

CODE = re.compile(r"```.*?```|`[^`\n]+`", re.DOTALL)
LINK = re.compile(r"\]\((?!https?:|#)([^)#\s]+)")
FILE_NAME = re.compile(r"\.(md|py|ts|tsx|json|yml|yaml|sh|css|toml|sql|template)$|^(Makefile|Dockerfile)$")
UNTRACKED = (".raw", ".env", "web/dist", "web/node_modules", "node_modules")


def tracked() -> set[str]:
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, check=True, capture_output=True, text=True).stdout
    files = [name for name in listed.split("\0") if name]
    return set(files) | {parent.as_posix() for name in files for parent in Path(name).parents}


TRACKED = tracked()
TOP_LEVEL = {name.split("/")[0] for name in TRACKED if (REPO / name).is_dir()}


def is_path(token: str) -> bool:
    if token.startswith(("/", "-", "~", "http", "…")) or any(mark in token for mark in "$…{}()=:|\"'"):
        return False
    if token.startswith(UNTRACKED) or "://" in token:
        return False
    first = token.split("/")[0]
    return "/" in token and (first in TOP_LEVEL or bool(FILE_NAME.search(token))) or bool(FILE_NAME.search(token))


def exists(path: str, folder: Path) -> bool:
    pattern = re.sub(r"<[^>]*>", "*", path).rstrip("/")
    bases = [REPO, REPO / "service/src/solidus", folder]
    return any(is_tracked(normpath(base.relative_to(REPO) / pattern)) for base in bases if base.is_relative_to(REPO))


def is_tracked(pattern: str) -> bool:
    parts = pattern.split("/")
    return any(len(names := name.split("/")) == len(parts) and all(map(fnmatchcase, names, parts))
               for name in TRACKED)


def missing_paths(document: Path) -> list[str]:
    text = document.read_text(encoding="utf-8")
    code = [token for span in CODE.findall(text) for token in span.strip("`").split()]
    named = {token.rstrip(".,;") for token in code if is_path(token.rstrip(".,;"))} | set(LINK.findall(text))
    return sorted(path for path in named if not exists(path, document.parent))


def test_every_path_a_document_names_exists():
    missing = {document.relative_to(REPO).as_posix(): paths
               for document in DOCUMENTS if (paths := missing_paths(document))}
    assert missing == {}


def test_a_path_that_does_not_exist_is_noticed(tmp_path):
    document = tmp_path / "page.md"
    document.write_text("`service/gone.py`, `gone.md`, [a](gone/), `make test`, `/api/x`, `.raw/sec/`")
    assert missing_paths(document) == ["gone.md", "gone/", "service/gone.py"]


def test_the_manual_stays_within_its_word_limit():
    for document in (REPO / "AGENTS.md", MANUAL):
        assert len(document.read_text(encoding="utf-8").split()) <= WORD_LIMIT


def test_the_manual_names_every_tool_in_one_table():
    text = MANUAL.read_text(encoding="utf-8")
    section = text.split("\n## Tools\n")[1].split("\n## ")[0]
    named = re.findall(r"^\| `(\w+)` \|", section, re.MULTILINE)
    assert sorted(named) == sorted(tool_names())


def test_the_manual_marks_every_tool_a_run_may_not_call():
    marked = re.findall(r"^\| `(\w+)` \|[^|]*\(not from a run\)", MANUAL.read_text(encoding="utf-8"), re.MULTILINE)
    assert sorted(marked) == sorted(OWNERS_OWN)
