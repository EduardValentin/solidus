"""Gives a git worktree its own compose project, image tag, host ports and test database."""
import fcntl
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

API_BASE_PORT = 8400
POSTGRES_BASE_PORT = 15400
PORT_KEYS = {"RESEARCH_API_PORT": API_BASE_PORT, "RESEARCH_POSTGRES_PORT": POSTGRES_BASE_PORT}
OWN_KEYS = ("COMPOSE_PROJECT_NAME", "RESEARCH_IMAGE_TAG", *PORT_KEYS, "RESEARCH_TEST_DATABASE_URL")
LOCK_NAME = "worktree-settings.lock"
SEC_CACHE = Path(".raw") / "sec"


class Refused(Exception):
    pass


def parse_settings(text: str) -> dict[str, str]:
    pairs = (line.partition("=") for line in text.splitlines() if not line.lstrip().startswith("#"))
    return {key.strip(): value.strip().strip("\"'") for key, separator, value in pairs if separator}


def project_name(folder: str) -> str:
    return "investing-research-" + re.sub(r"[^a-z0-9_-]", "-", folder.lower())


def taken_slots(texts: Iterable[str]) -> set[int]:
    return {int(settings[key]) - base
            for settings in map(parse_settings, texts)
            for key, base in PORT_KEYS.items()
            if settings.get(key, "").isdigit()}


def free_slot(taken: set[int]) -> int:
    return next(slot for slot in range(len(taken) + 1) if slot not in taken)


def settings_text(project: str, slot: int) -> str:
    api_port, postgres_port = API_BASE_PORT + slot, POSTGRES_BASE_PORT + slot
    values = (project, project, api_port, postgres_port,
              f"postgresql://research:research@localhost:{postgres_port}/research_test")
    return "".join(f"{key}={value}\n" for key, value in zip(OWN_KEYS, values))


def has_own_ports(text: str, main_text: str) -> bool:
    own, shared = parse_settings(text), parse_settings(main_text)
    return all(key in own and own[key] != shared.get(key) for key in PORT_KEYS)


def without_own_keys(text: str) -> str:
    return "".join(line for line in text.splitlines(keepends=True)
                   if line.partition("=")[0].strip() not in OWN_KEYS)


def appended(text: str, block: str) -> str:
    separator = "" if not text or text.endswith("\n") else "\n"
    return text + separator + block


def configure(main: Path, worktree: Path, others: Iterable[Path]) -> str:
    if worktree == main:
        return "this is the main checkout: its settings are not changed"
    environment = worktree / ".env"
    main_text = _read(main / ".env")
    text = _read(environment)
    if not environment.exists():
        if not (main / ".env").exists():
            raise Refused(f"{main / '.env'} is missing: copy .env.example to it and set SR_SEC_USER_AGENT")
        text = without_own_keys(main_text)
    elif has_own_ports(text, main_text):
        return "this worktree already has its own settings"
    slot = free_slot(taken_slots(_read(other / ".env") for other in others if other != worktree))
    _write_private(environment, appended(text, settings_text(project_name(worktree.name), slot)))
    return f"wrote .env: API port {API_BASE_PORT + slot}, Postgres port {POSTGRES_BASE_PORT + slot}"


def copy_sec_cache(main: Path, worktree: Path) -> bool:
    source, target = main / SEC_CACHE, worktree / SEC_CACHE
    if target.exists() or not source.is_dir():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name("sec.partial")
    shutil.rmtree(partial, ignore_errors=True)
    if subprocess.run(["cp", "-c", "-R", str(source), str(partial)], capture_output=True).returncode != 0:
        shutil.rmtree(partial, ignore_errors=True)
        shutil.copytree(source, partial)
    partial.rename(target)
    return True


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _write_private(path: Path, text: str) -> None:
    partial = path.with_name(".env.partial")
    partial.unlink(missing_ok=True)
    with os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as file:
        file.write(text)
    partial.replace(path)


def _git(*arguments: str) -> str:
    return subprocess.run(["git", *arguments], check=True, capture_output=True, text=True).stdout.strip()


def _worktrees() -> list[Path]:
    """The main checkout comes first."""
    listing = _git("worktree", "list", "--porcelain")
    return [Path(line.removeprefix("worktree ")) for line in listing.splitlines() if line.startswith("worktree ")]


def main() -> int:
    worktree = Path(_git("rev-parse", "--show-toplevel"))
    common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    try:
        with open(common / LOCK_NAME, "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            worktrees = _worktrees()
            print(configure(worktrees[0], worktree, worktrees))
    except Refused as refusal:
        print(refusal, file=sys.stderr)
        return 1
    if worktree != worktrees[0] and copy_sec_cache(worktrees[0], worktree):
        print("copied the SEC cache from the main checkout")
    return 0


if __name__ == "__main__":
    sys.exit(main())
