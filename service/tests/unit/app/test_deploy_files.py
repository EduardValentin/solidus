import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
APPLICATION = "deploy/docker-compose.application.yml"
INFRASTRUCTURE = "deploy/docker-compose.infrastructure.yml"
ROUTE_TEMPLATE = "deploy/traefik/test.yml.template"
HOST_SECRETS = (
    "RESEARCH_DATABASE_URL", "SR_SEC_USER_AGENT", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY",
    "POSTGRES_PASSWORD", "BACKUP_RESTIC_PASSWORD",
)
MEMORY_FOR_ALL_THREE = 1_000_000_000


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


def deploy_files():
    return [path for path in (ROOT / "deploy").rglob("*") if path.is_file()]


def test_no_deploy_file_names_a_secret():
    assert deploy_files()
    named = [(path.name, secret) for path in deploy_files() for secret in HOST_SECRETS if secret in path.read_text()]
    assert named == []


def test_only_the_configuration_and_its_tests_name_the_billed_key():
    listed = subprocess.run(
        ["git", "grep", "-l", "--untracked", "ANTHROPIC_API_KEY", "--", ":!docs"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    assert [path for path in listed if not path.startswith("service/tests/unit/app/")] == ["service/src/solidus/app/config.py"]


def test_the_worker_waits_for_a_healthy_api():
    blocks = service_blocks(text_of(APPLICATION))
    assert re.search(r"depends_on:\n +api:\n +condition: service_healthy\n", blocks["worker"])
    assert "http://127.0.0.1:8321${APP_BASE_PATH}/api/health" in blocks["api"]


def test_only_the_api_joins_the_edge_network():
    application = service_blocks(text_of(APPLICATION))
    assert "      - edge\n" in application["api"]
    assert "edge" not in application["worker"]
    assert "edge" not in text_of(INFRASTRUCTURE)
    assert "ports:" not in text_of(APPLICATION) + text_of(INFRASTRUCTURE)


def test_the_containers_together_leave_memory_for_the_other_apps():
    blocks = service_blocks(text_of(APPLICATION)) | service_blocks(text_of(INFRASTRUCTURE))
    assert sorted(blocks) == ["api", "postgres", "worker"]
    limits = [re.search(r" mem_limit: (\d+)m\n +memswap_limit: (\d+)m\n", block).groups() for block in blocks.values()]
    assert all(memory == with_swap for memory, with_swap in limits)
    assert sum(int(memory) for memory, _ in limits) * 1024 * 1024 < MEMORY_FOR_ALL_THREE


def test_the_route_is_limited_to_the_owner_addresses():
    template = text_of(ROUTE_TEMPLATE)
    middleware = "investing-research-test-owner-only"
    assert f"{middleware}:\n      ipAllowList:\n        sourceRange: [__OWNER_SOURCE_RANGES__]\n" in template
    assert f"middlewares:\n        - {middleware}\n" in template
    assert template.count("rule:") == 1
