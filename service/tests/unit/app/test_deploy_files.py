import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def text_of(path):
    return (ROOT / path).read_text()


def service_blocks(compose):
    services = re.search(r"^services:\n(.*?)(?=^\S|\Z)", compose, re.M | re.S)[1]
    _, *named = re.split(r"^  ([\w-]+):\n", services, flags=re.M)
    return dict(zip(named[::2], named[1::2]))


def test_compose_builds_the_image_from_the_root():
    blocks = service_blocks(text_of("compose.yaml"))
    for name in ("migrate", "research-data", "worker"):
        assert "    build: {context: ., dockerfile: Dockerfile}\n" in blocks[name]
    assert (ROOT / "Dockerfile").is_file()
    assert not (ROOT / "service/Dockerfile").exists()
    assert not (ROOT / "service/.dockerignore").exists()


def test_the_build_context_holds_only_what_the_image_copies():
    rules = [line for line in text_of(".dockerignore").splitlines() if line and not line.startswith("#")]
    assert rules[0] == "*"
    let_in = {rule.removeprefix("!") for rule in rules if rule.startswith("!")}
    copied = {
        source
        for line in text_of("Dockerfile").splitlines() if line.startswith("COPY ") and "--from=" not in line
        for source in line.split()[1:-1]
    }
    assert let_in == copied
