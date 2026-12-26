import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).parents[4]
THIS_FILE = Path(__file__).relative_to(REPO).as_posix()
GONE = re.compile(
    r"swot|deeper[ _-]report|resting[ _-]on[ _-]older[ _-]data|place_tables|check_report|update_index|tickers/",
    re.IGNORECASE)
MODEL = re.compile(
    r"(?<![a-z])(?:haiku|sonnet|opus|fable|gemini|llama|mistral|deepseek|grok)(?![a-z])|(?<![a-z])gpt-?\d|claude-[a-z]+-\d",
    re.IGNORECASE)
MAY_NAME_A_MODEL = ("service/src/solidus/agent_runtimes/claude_sdk/", "service/src/solidus/app/config.py",
                    ".env.example", "deploy/env/")
LOCK_FILES = ("service/uv.lock", "web/pnpm-lock.yaml")


def tracked_texts() -> dict[str, str]:
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, check=True, capture_output=True, text=True).stdout
    texts = {}
    for name in filter(None, listed.split("\0")):
        path = REPO / name
        if name == THIS_FILE or path.is_symlink() or not path.is_file():
            continue
        try:
            texts[name] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return texts


def named(pattern: re.Pattern, texts: dict[str, str]) -> list[str]:
    return [f"{name}:{number} names {found.group(0)}"
            for name, text in texts.items()
            for number, line in enumerate([name, *text.splitlines()])
            if (found := pattern.search(line))]


def test_no_tracked_file_names_what_is_gone():
    assert named(GONE, tracked_texts()) == []


def test_only_the_adapter_and_the_settings_name_a_model():
    elsewhere = {name: text for name, text in tracked_texts().items() if not name.startswith(MAY_NAME_A_MODEL + LOCK_FILES)}
    assert named(MODEL, elsewhere) == []


@pytest.mark.parametrize(("pattern", "line"), [
    (GONE, "a SWOT of the company"), (GONE, "a Deeper-Report"), (GONE, "resting on older data"),
    (GONE, "call place_tables"), (GONE, "tickers/NKE"), (MODEL, "uses Opus"), (MODEL, "claude-haiku-9"),
    (MODEL, "--color-sonnet-page"), (MODEL, "gpt-9"), (MODEL, "claude-newfamily-5"),
])
def test_a_banned_name_is_seen(pattern, line):
    assert len(named(pattern, {"sample.md": line})) == 1


def test_a_word_that_only_holds_a_models_name_is_not_one():
    assert named(MODEL, {"sample.md": "an affable magnum opusculum, grokking kernel/tickers.py"}) == []
