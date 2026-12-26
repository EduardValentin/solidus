import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
APPLICATION = "deploy/docker-compose.application.yml"
INFRASTRUCTURE = "deploy/docker-compose.infrastructure.yml"
ROUTE_TEMPLATE = "deploy/traefik/test.yml.template"
HOST_SECRETS = (
    "RESEARCH_DATABASE_URL", "SR_SEC_USER_AGENT", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY",
    "POSTGRES_PASSWORD", "BACKUP_RESTIC_PASSWORD",
)


def text_of(path):
    return (ROOT / path).read_text()


def blocks_under(key, yaml):
    section = re.search(rf"^{key}:\n(.*?)(?=^\S|\Z)", yaml, re.M | re.S)[1]
    _, *named = re.split(r"^  ([\w-]+):\n", section, flags=re.M)
    return dict(zip(named[::2], named[1::2]))


def service_blocks(compose):
    return blocks_under("services", compose)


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


def test_the_image_builds_the_frontend_and_serves_it_without_node():
    dockerfile = text_of("Dockerfile")
    build, served = dockerfile.split("\nFROM python:")
    assert build.startswith("FROM node:")
    assert "pnpm --dir web install --frozen-lockfile" in build
    assert "pnpm --dir web build" in build
    assert "COPY --from=frontend /app/web/dist ./web-dist\n" in served
    assert "RESEARCH_FRONTEND_DIR=/app/web-dist" in served
    assert {"web/node_modules", "web/dist"} <= set(text_of(".dockerignore").splitlines())


def deploy_files():
    return [path for path in (ROOT / "deploy").rglob("*") if path.is_file()]


NO_TOKEN = 'CLAUDE_CODE_OAUTH_TOKEN: ""\n'


def test_no_deploy_file_names_a_secret():
    assert deploy_files()
    named = [(path.name, secret) for path in deploy_files()
             for secret in HOST_SECRETS if secret in path.read_text().replace(NO_TOKEN, "")]
    assert named == []


def test_only_the_configuration_and_its_tests_name_the_billed_key():
    listed = subprocess.run(
        ["git", "grep", "-l", "--untracked", "ANTHROPIC_API_KEY", "--", ":!docs"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    tests = ("service/tests/unit/app/", "service/tests/unit/interfaces/http/test_http_api.py")
    assert [path for path in listed if not path.startswith(tests)] == ["service/src/solidus/app/config.py"]


def test_only_the_worker_receives_the_claude_token():
    application = text_of(APPLICATION)
    blocks = service_blocks(application)
    assert f"    environment:\n      <<: *environment\n      {NO_TOKEN}" in blocks["api"]
    assert "environment" not in blocks["worker"]
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in application.split("\nservices:\n")[0] + blocks["worker"]


def test_the_worker_waits_for_a_healthy_api():
    blocks = service_blocks(text_of(APPLICATION))
    assert re.search(r"depends_on:\n +api:\n +condition: service_healthy\n", blocks["worker"])
    assert "http://127.0.0.1:8321${APP_BASE_PATH}/api/health" in blocks["api"]


def test_the_api_and_the_worker_are_one_image_in_two_modes():
    application = text_of(APPLICATION)
    assert re.findall(r"^ +image: (.*)$", application, re.M) == ["${APP_IMAGE:?APP_IMAGE is required}"]
    assert re.search(r"^x-app: &app\n  image: ", application, re.M)
    blocks = service_blocks(application)
    assert sorted(blocks) == ["api", "worker"]
    for mode, block in blocks.items():
        assert "    <<: *app\n" in block
        assert re.findall(r"^    command: (.*)$", block, re.M) == [f'["{mode}"]']


def test_postgres_keeps_its_data_on_the_host():
    postgres = service_blocks(text_of(INFRASTRUCTURE))["postgres"]
    [mount] = re.findall(r'^    volumes: \["(.*)"\]$', postgres, re.M)
    folder, mounted_at = mount.rsplit(":", 1)
    assert folder == "${SRV_ROOT:-/srv}/postgres/data/investing-research"
    [data_folder] = re.findall(r"^      PGDATA: (.*)$", postgres, re.M)
    assert data_folder == f"{mounted_at}/pgdata"


def test_only_the_api_joins_the_edge_network():
    application = service_blocks(text_of(APPLICATION))
    assert "      - edge\n" in application["api"]
    assert "edge" not in application["worker"]
    assert "edge" not in text_of(INFRASTRUCTURE)
    assert "ports:" not in text_of(APPLICATION) + text_of(INFRASTRUCTURE)


def test_the_api_joins_its_own_proxy_network():
    networks = blocks_under("networks", text_of(APPLICATION))
    assert "    external: true\n    name: investing-research-${DEPLOY_ENV}-edge\n" in networks["edge"]


def test_each_container_has_its_memory_limit():
    blocks = service_blocks(text_of(APPLICATION)) | service_blocks(text_of(INFRASTRUCTURE))
    limits = {
        name: re.search(r" mem_limit: (\d+)m\n +memswap_limit: (\d+)m\n", block).groups()
        for name, block in blocks.items()
    }
    # Only Postgres may swap: a killed Postgres process restarts them all and fails every open run
    assert limits == {"api": ("320", "320"), "worker": ("512", "512"), "postgres": ("320", "448")}


POOL_SIZE = 4
POOLS_OF_THE_API, POOLS_OF_THE_WORKER = 13, 9
# Superuser's reserved slots, the migration's two, the backup and a psql session
OTHER_CONNECTIONS = 3 + 2 + 2


def postgres_settings():
    postgres = service_blocks(text_of(INFRASTRUCTURE))["postgres"]
    return dict(re.findall(r"^      - (\w+)=(\w+)$", postgres, re.M))


def test_postgres_is_set_to_stay_well_under_its_memory_limit():
    settings = postgres_settings()
    megabytes = {name: int(settings[name].removesuffix("MB")) for name in ("shared_buffers", "maintenance_work_mem")}
    assert megabytes["shared_buffers"] * 4 <= 320
    assert int(settings["autovacuum_max_workers"]) * megabytes["maintenance_work_mem"] <= 16
    assert settings["max_parallel_workers_per_gather"] == settings["max_parallel_maintenance_workers"] == "0"
    assert settings["jit"] == "off"
    assert settings["backend_flush_after"] == "256kB"
    every_connection = (POOLS_OF_THE_API + POOLS_OF_THE_WORKER) * POOL_SIZE + OTHER_CONNECTIONS
    assert int(settings["max_connections"]) >= every_connection


def test_the_server_works_one_step_of_a_run_at_a_time():
    shared = text_of(APPLICATION).split("\nservices:\n")[0]
    assert '    RESEARCH_PARALLEL_STEPS: "1"\n' in shared


def test_the_route_is_limited_to_the_owner_addresses():
    template = text_of(ROUTE_TEMPLATE)
    middleware = "investing-research-test-owner-only"
    assert f"{middleware}:\n      ipAllowList:\n        sourceRange: [__OWNER_SOURCE_RANGES__]\n" in template
    assert f"middlewares:\n        - {middleware}\n" in template
    assert template.count("rule:") == 1


STUB_DOCKER = """#!/bin/bash
echo "$*" >> "$CALLS"
case "$*" in
  login*) cat > /dev/null ;;
  *" exec "*) printf '%s' "$HEALTH_ANSWER" ;;
  "image ls "*) awk -v repository="${@: -1}" '$1 == repository { print $2, $3, $4 }' "$IMAGES" ;;
  "image inspect "*) awk -v reference="${@: -1}" '$1 "@" $4 == reference { print $2; found = 1 } END { exit !found }' "$IMAGES" || exit 1 ;;
  "container inspect "*) [[ -n "$RUNNING_IMAGE" ]] && echo "$RUNNING_IMAGE" || exit 1 ;;
  "info "*) echo /var/lib/docker ;;
esac
[[ -z "$FAILING_CALL" || "$*" != *"$FAILING_CALL"* ]]
"""
HEALTHY = '{"status":"ok"}'
TOKEN = "stand-in-token"
STUB_DF = """#!/bin/bash
echo "Filesystem 1024-blocks Used Available Capacity Mounted on"
echo "/dev/sda1 28000000 0 $FREE_KB 0% /"
"""
REPOSITORY = "ghcr.io/owner/solidus"
OTHER_REPOSITORY = "ghcr.io/owner/other-app"
THREE_GB_IN_KB = 3 * 1024 * 1024


@pytest.fixture
def host(tmp_path):
    root = tmp_path / "srv"
    for folder in ("apps/investing-research", "postgres", "edge/dynamic"):
        (root / folder).mkdir(parents=True)
    for secret in ("apps/investing-research/.env", "postgres/investing-research.env"):
        (root / secret).write_text("STAND_IN=stand-in-secret\n")
    (tmp_path / "bin").mkdir()
    for name, script in (("docker", STUB_DOCKER), ("df", STUB_DF)):
        stub = tmp_path / "bin" / name
        stub.write_text(script)
        stub.chmod(0o755)
    (tmp_path / "images").touch()
    return root


def deploy(host, **changed):
    settings = {
        "PATH": f"{host.parent / 'bin'}:{os.environ['PATH']}",
        "TMPDIR": str(host.parent),
        "CALLS": str(host.parent / "calls"),
        "FAILING_CALL": "",
        "HEALTH_ANSWER": HEALTHY,
        "IMAGES": str(host.parent / "images"),
        "RUNNING_IMAGE": "",
        "FREE_KB": str(THREE_GB_IN_KB),
        "SRV_ROOT": str(host),
        "APP_IMAGE": "ghcr.io/owner/solidus@sha256:" + "a" * 64,
        "EDGE_HOSTNAME": "edge.example.net",
        "OWNER_SOURCE_IPS": "100.64.0.1, 100.64.0.2",
        "HOST_LABEL": "edge.example.net",
        "GHCR_USERNAME": "owner[bot]",
    } | changed
    ran = subprocess.run(
        ["bash", str(ROOT / "deploy/scripts/deploy.sh")], env=settings, input=TOKEN + "\n",
        capture_output=True, text=True, timeout=30,
    )
    calls = host.parent / "calls"
    return ran, calls.read_text().splitlines() if calls.exists() else []


def on_the_host(host, *images):
    lines = [f"{repository} sha256:id-{name} <none> sha256:{name * 64}\n" for repository, name in images]
    (host.parent / "images").write_text("".join(lines))


def removed(calls):
    return [call.removeprefix("image rm ") for call in calls if call.startswith("image rm ")]


def by_digest(name, repository=REPOSITORY):
    return f"{repository}@sha256:{name * 64}"


def test_only_the_running_image_is_kept_before_the_pull(host):
    on_the_host(host, (REPOSITORY, "d"), (REPOSITORY, "c"), (REPOSITORY, "b"), (OTHER_REPOSITORY, "e"))
    ran, calls = deploy(host, RUNNING_IMAGE="sha256:id-c")
    assert ran.returncode == 0, ran.stderr
    assert removed(calls) == [by_digest("d"), by_digest("b")]
    pull = next(place for place, call in enumerate(calls) if call.startswith("pull "))
    assert all(place < pull for place, call in enumerate(calls) if call.startswith("image rm "))


@pytest.mark.parametrize("running", ["", "sha256:id-a"])
def test_the_image_being_deployed_and_the_newest_other_are_kept_when_no_other_one_runs(host, running):
    on_the_host(host, (REPOSITORY, "a"), (REPOSITORY, "c"), (REPOSITORY, "b"))
    ran, calls = deploy(host, RUNNING_IMAGE=running)
    assert ran.returncode == 0, ran.stderr
    assert removed(calls) == [by_digest("b")]


def test_a_tagged_old_image_is_removed_by_its_tag(host):
    (host.parent / "images").write_text(f"{REPOSITORY} sha256:id-b old sha256:{'b' * 64}\n")
    _, calls = deploy(host, RUNNING_IMAGE="sha256:id-c")
    assert removed(calls) == [f"{REPOSITORY}:old"]


def test_nothing_is_forced_or_pruned(host):
    on_the_host(host, (REPOSITORY, "c"), (REPOSITORY, "b"), (OTHER_REPOSITORY, "e"))
    _, calls = deploy(host)
    assert removed(calls) == [by_digest("b")]
    assert not [call for call in calls if "prune" in call or call.startswith("image rm -") or "--force" in call]


def test_an_image_that_cannot_be_removed_does_not_fail_the_deploy(host):
    on_the_host(host, (REPOSITORY, "d"), (REPOSITORY, "c"), (REPOSITORY, "b"))
    ran, calls = deploy(host, RUNNING_IMAGE="sha256:id-d", FAILING_CALL="image rm " + by_digest("c"))
    assert ran.returncode == 0, ran.stderr
    assert f"could not remove the old image {by_digest('c')}" in ran.stdout
    assert removed(calls) == [by_digest("c"), by_digest("b")]


def test_images_that_cannot_be_listed_do_not_fail_the_deploy(host):
    ran, calls = deploy(host, FAILING_CALL="image ls ")
    assert ran.returncode == 0, ran.stderr
    assert "could not be listed" in ran.stdout
    assert removed(calls) == []


def test_too_little_space_is_refused_before_anything_is_replaced(host):
    on_the_host(host, (REPOSITORY, "c"), (REPOSITORY, "b"))
    ran, calls = deploy(host, FREE_KB=str(THREE_GB_IN_KB - 1))
    assert ran.returncode != 0
    assert "deploy refused: less than 3 GB is free" in ran.stderr
    assert "deploy again" in ran.stderr
    assert removed(calls) == [by_digest("b")]
    assert not [call for call in calls if " up " in call or call.startswith(("pull ", "login "))]
    assert not route_of(host).exists()


@pytest.mark.parametrize("file", ["infrastructure", "application"])
def test_a_configuration_compose_cannot_read_is_refused_without_its_words(host, file):
    docker = host.parent / "bin/docker"
    docker.write_text(STUB_DOCKER.replace(
        'case "$*" in\n', f'case "$*" in\n  *"{file}.yml config"*) echo "bad line stand-in-secret" | tee /dev/stderr; exit 1 ;;\n'))
    ran, calls = deploy(host)
    assert ran.returncode != 0
    assert f"deploy refused: Docker Compose cannot read the {file} configuration" in ran.stderr
    assert "stand-in-secret" not in ran.stdout + ran.stderr
    assert not [call for call in calls if " up " in call or call.startswith(("image ", "pull ", "login "))]


def test_a_missing_proxy_network_is_refused_before_the_app_starts(host):
    ran, calls = deploy(host, FAILING_CALL="network inspect investing-research-test-edge")
    assert ran.returncode != 0
    assert "deploy refused: the proxy network is missing; the host's edge stack creates it" in ran.stderr
    assert not [call for call in calls if "application.yml up" in call]
    assert not route_of(host).exists()


def route_of(host):
    return host / "edge/dynamic/investing-research-test.yml"


@pytest.mark.parametrize("secret", ["apps/investing-research/.env", "postgres/investing-research.env"])
@pytest.mark.parametrize("state", ["missing", "empty"])
def test_the_deploy_script_fails_without_the_secret_files(host, secret, state):
    (host / secret).unlink()
    if state == "empty":
        (host / secret).touch()
    ran, calls = deploy(host)
    assert ran.returncode != 0
    assert f"{secret} is missing or empty" in ran.stderr
    assert calls == []


def test_the_deploy_script_starts_the_stack_and_writes_the_route(host):
    ran, calls = deploy(host)
    assert ran.returncode == 0, ran.stderr
    order = ["infrastructure.yml config --quiet", "application.yml config --quiet", "login ghcr.io", "infrastructure.yml up", "pull --quiet ghcr.io/owner/", "application.yml up", "exec -T api", "logout ghcr.io"]
    positions = [next(place for place, call in enumerate(calls) if step in call) for step in order]
    assert positions == sorted(positions)
    route = route_of(host).read_text()
    assert "sourceRange: [100.64.0.1/32, 100.64.0.2/32]" in route
    assert "rule: Host(`edge.example.net`) && PathPrefix(`/investing-research`)" in route
    assert "__" not in route
    assert [path.name for path in route_of(host).parent.iterdir()] == ["investing-research-test.yml"]
    assert (host / "documents/investing-research").is_dir()
    assert (host / "sec-cache/investing-research").is_dir()


def test_the_deploy_script_prints_no_value(host):
    ran, calls = deploy(host)
    printed = ran.stdout + ran.stderr
    for value in (TOKEN, "stand-in-secret", "100.64.0.1", "edge.example.net", "owner"):
        assert value not in printed
    assert TOKEN not in "\n".join(calls)


@pytest.mark.parametrize("answer", ["", '{"detail":"Not Found"}', HEALTHY + "x"])
def test_a_wrong_health_answer_fails_the_deploy(host, answer):
    ran, calls = deploy(host, HEALTH_ANSWER=answer)
    assert ran.returncode != 0
    assert "health check" in ran.stderr
    assert calls[-1] == "logout ghcr.io"


def test_an_api_that_does_not_answer_the_health_check_fails_the_deploy(host):
    ran, _ = deploy(host, FAILING_CALL=" exec ")
    assert ran.returncode != 0
    assert "health check" in ran.stderr


def test_the_health_check_asks_the_given_path(host):
    _, calls = deploy(host, HEALTH_PATH="/api/wrong")
    [asked] = [call for call in calls if " exec " in call]
    assert asked.endswith("http://127.0.0.1:8321/investing-research/api/wrong")


@pytest.mark.parametrize("step", ["login", "infrastructure.yml up", "pull", "application.yml up"])
def test_a_step_that_fails_ends_the_deploy_before_the_route(host, step):
    ran, _ = deploy(host, FAILING_CALL=step)
    assert ran.returncode != 0
    assert "deploy failed" in ran.stderr
    assert not route_of(host).exists()


@pytest.mark.parametrize("name, value", [
    ("APP_IMAGE", ""),
    ("APP_IMAGE", "ghcr.io/owner/solidus:latest"),
    ("EDGE_HOSTNAME", ""),
    ("EDGE_HOSTNAME", "edge`) || Host(`other"),
    ("OWNER_SOURCE_IPS", ""),
    ("OWNER_SOURCE_IPS", " , "),
    ("OWNER_SOURCE_IPS", "100.64.0.1,0.0.0.0/0"),
    ("OWNER_SOURCE_IPS", "100.64.0.1,300.1.1.1"),
    ("OWNER_SOURCE_IPS", "fd7a::1"),
    ("HOST_LABEL", ""),
    ("GHCR_USERNAME", ""),
    ("HEALTH_PATH", "api/health"),
])
def test_a_value_it_cannot_use_is_refused_by_name(host, name, value):
    ran, calls = deploy(host, **{name: value})
    assert ran.returncode != 0
    [line] = ran.stderr.strip().splitlines()
    assert name in line
    assert not value.strip(" ,") or value not in line
    assert calls == []


WORKFLOW = ".github/workflows/ci.yml"
CONNECT = ".github/actions/remote-connect/action.yml"
ADDRESS_SECRETS = ("TEST_NODE_HOSTNAME", "TEST_EDGE_HOSTNAME", "TEST_OWNER_SOURCE_IPS", "TEST_SSH_KNOWN_HOSTS")


def jobs():
    return blocks_under("jobs", text_of(WORKFLOW))


def test_every_job_runs_on_a_machine_of_github():
    named = [re.findall(r"^    runs-on: (.*)$", block, re.M) for block in jobs().values()]
    assert named == [["ubuntu-24.04"]] * len(jobs())
    assert "self-hosted" not in text_of(WORKFLOW)


def test_main_is_the_only_branch_that_is_pushed_and_deployed():
    workflow = text_of(WORKFLOW)
    assert "  push:\n    branches: [main]\n" in workflow
    assert workflow.count("        if: github.ref == 'refs/heads/main'\n") == 2
    assert "pull_request_target" not in workflow
    assert re.search(r"^permissions:\n  contents: read\n\n", workflow, re.M)


def test_the_addresses_are_secrets_and_the_base_path_is_a_variable():
    workflow = text_of(WORKFLOW)
    for name in ADDRESS_SECRETS:
        assert f"secrets.{name} }}}}" in workflow
        assert f"vars.{name}" not in workflow
    assert re.findall(r"vars\.(\w+)", workflow) == ["TEST_APP_BASE_PATH"]


def test_only_the_deploy_job_reads_secrets_and_only_in_the_test_environment():
    assert [name for name, block in jobs().items() if "secrets." in block] == ["deploy_test"]
    assert "    environment: test\n" in jobs()["deploy_test"]


def test_the_image_is_named_after_the_repository():
    assert "ghcr.io/${owner}/solidus:${GITHUB_SHA}" in jobs()["image"]


LOCK_USERS = {"unit-tests": "make test", "postgres-tests": "service/tests/postgres", "image": "docker/build-push-action"}
UPGRADE = "uv lock --project service --upgrade-package claude-agent-sdk"


def test_the_newest_agent_sdk_is_resolved_once_for_the_tests_and_the_image():
    assert text_of(WORKFLOW).count("--upgrade-package") == 1
    assert UPGRADE in jobs()["agent-sdk"]
    assert "          name: uv-lock\n          path: service/uv.lock\n" in jobs()["agent-sdk"]
    for job, use in LOCK_USERS.items():
        block = jobs()[job]
        assert "    needs: agent-sdk\n" in block
        assert block.index("          name: uv-lock\n          path: service\n") < block.index(use)


def test_the_agent_sdk_may_move_by_patch_releases_only():
    assert '"claude-agent-sdk>=0.2.205,<0.3",' in text_of("service/pyproject.toml")


def test_a_weekly_run_keeps_clear_of_the_backup():
    assert '  schedule:\n    - cron: "17 1 * * 0"\n' in text_of(WORKFLOW)


def test_the_deploy_job_runs_only_for_main():
    assert "      deployable: ${{ github.ref == 'refs/heads/main' }}\n" in jobs()["image"]
    assert (
        "    if: github.event_name != 'pull_request' && needs.image.outputs.deployable == 'true'\n"
    ) in jobs()["deploy_test"]


CHECKS = ("unit-tests", "postgres-tests", "frontend-tests", "frontend-e2e", "image")


@pytest.mark.parametrize("job", ["all_checks", "deploy_test"])
def test_the_gate_and_the_deploy_wait_for_every_check(job):
    [needed] = re.findall(r"^    needs: \[(.*)\]$", jobs()[job], re.M)
    assert sorted(needed.split(", ")) == sorted(CHECKS)


def test_the_gate_runs_on_every_event_even_when_a_check_failed():
    gate = jobs()["all_checks"]
    assert "    name: All checks passed\n" in gate
    assert "    if: always()\n" in gate


def test_no_failure_is_ignored():
    assert "continue-on-error" not in text_of(WORKFLOW)


def run_gate(results):
    gate = jobs()["all_checks"]
    variables = dict(re.findall(r"^          (\w+): \$\{\{ needs\.([\w-]+)\.result \}\}$", gate, re.M))
    assert sorted(variables.values()) == sorted(CHECKS)
    script = gate.split("        run: |\n", 1)[1]
    environment = {name: results[job] for name, job in variables.items()}
    return subprocess.run(["bash", "-e", "-c", script], env=os.environ | environment, capture_output=True, text=True)


def test_the_gate_passes_when_every_check_succeeded():
    assert run_gate(dict.fromkeys(CHECKS, "success")).returncode == 0


@pytest.mark.parametrize("job", CHECKS)
@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
def test_the_gate_fails_when_one_check_did_not_succeed(job, result):
    assert run_gate(dict.fromkeys(CHECKS, "success") | {job: result}).returncode == 1


def test_there_is_no_production_job():
    assert sorted(jobs()) == ["agent-sdk", "all_checks", "deploy_test", "frontend-e2e", "frontend-tests", "image", "postgres-tests", "unit-tests"]
    assert "prod" not in text_of(WORKFLOW).lower()


def test_only_the_image_job_may_write_packages():
    assert [name for name, block in jobs().items() if "packages: write" in block] == ["image"]
    assert text_of(WORKFLOW).count("packages: write") == 1


def test_the_deploy_job_passes_what_the_script_reads():
    script = text_of("deploy/scripts/deploy.sh")
    read = set(re.findall(r"^require_match (\w+)", script, re.M))
    passed = set(re.findall(r'^ +"(\w+)=\$\{\1\}"$', jobs()["deploy_test"], re.M))
    assert passed == read


STUB_GH = """#!/bin/bash
echo "$*" >> "$CALLS"
[[ -n "$BRANCH_HEAD" ]] || exit 1
echo "$BRANCH_HEAD"
"""
HEAD_CHECK = "Check that this commit is still the head of its branch"
DEPLOYED_SHA = "a" * 40


def deploy_steps():
    _, *steps = re.split(r"^      - ", jobs()["deploy_test"], flags=re.M)
    return {step.splitlines()[0].removeprefix("name: "): step for step in steps}


def run_head_check(tmp_path, branch_head):
    script = deploy_steps()[HEAD_CHECK].split("        run: |\n", 1)[1]
    stub = tmp_path / "gh"
    stub.write_text(STUB_GH)
    stub.chmod(0o755)
    calls, outputs = tmp_path / "calls", tmp_path / "outputs"
    environment = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "CALLS": str(calls),
        "BRANCH_HEAD": branch_head,
        "GITHUB_OUTPUT": str(outputs),
        "GITHUB_REPOSITORY": "owner/solidus",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": DEPLOYED_SHA,
    }
    ran = subprocess.run(["bash", "-e", "-c", script], env=environment, capture_output=True, text=True)
    asked = calls.read_text() if calls.exists() else ""
    return ran, outputs.read_text() if outputs.exists() else "", asked


def test_the_head_of_the_branch_is_deployed(tmp_path):
    ran, outputs, asked = run_head_check(tmp_path, DEPLOYED_SHA)
    assert ran.returncode == 0, ran.stderr
    assert outputs == "current=true\n"
    assert "repos/owner/solidus/git/ref/heads/main " in asked


def test_a_commit_the_branch_has_moved_past_is_skipped_and_passes(tmp_path):
    ran, outputs, _ = run_head_check(tmp_path, "b" * 40)
    assert ran.returncode == 0, ran.stderr
    assert outputs == "current=false\n"
    assert f"Not deploying {DEPLOYED_SHA}: the head of main is now {'b' * 40}." in ran.stdout


def test_a_branch_head_that_cannot_be_read_fails_the_deploy(tmp_path):
    ran, outputs, _ = run_head_check(tmp_path, "")
    assert ran.returncode != 0
    assert outputs == ""


def test_every_step_that_changes_the_host_follows_the_head_check():
    steps = deploy_steps()
    names = list(steps)
    changing = ["Copy the deploy files to the host", "Run the deploy on the host"]
    assert names[names.index(HEAD_CHECK) - 1] == "Connect to the TEST host"
    assert names[names.index(HEAD_CHECK) + 1:][:2] == changing
    assert "        id: head\n" in steps[HEAD_CHECK]
    assert "if:" not in steps[HEAD_CHECK]
    for name in changing:
        assert "        if: steps.head.outputs.current == 'true'\n" in steps[name]


MASKING = "Mask each address"


def step_script(step, indent):
    lines = step.split(f"{indent}run: |\n", 1)[1].splitlines()
    body = indent + "  "
    script = []
    for line in lines:
        if line and not line.startswith(body):
            break
        script.append(line.removeprefix(body))
    return "\n".join(script)


def run_masking(**secrets):
    script = step_script(deploy_steps()[MASKING], "        ")
    environment = {"PATH": os.environ["PATH"]} | dict.fromkeys(ADDRESS_SECRETS, "") | secrets
    ran = subprocess.run(["bash", "-e", "-c", script], env=environment, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert all(line.startswith("::add-mask::") for line in ran.stdout.splitlines())
    return {line.removeprefix("::add-mask::") for line in ran.stdout.splitlines()}


def test_the_addresses_are_masked_before_any_other_step_reads_them():
    names = list(deploy_steps())
    assert names[names.index(MASKING) + 1] == "Check the deploy configuration"
    assert not [name for name in names[:names.index(MASKING)] if "secrets." in deploy_steps()[name]]


def host_key(folder, name):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(folder / name)], check=True)
    kind, key, *_ = (folder / f"{name}.pub").read_text().split()
    listed = subprocess.run(["ssh-keygen", "-lf", str(folder / f"{name}.pub")], capture_output=True, text=True, check=True)
    return kind, key, listed.stdout.split()[1].removeprefix("SHA256:")


def test_each_part_of_each_address_is_masked_by_itself(tmp_path):
    kind, first, first_print = host_key(tmp_path, "one")
    _, second, second_print = host_key(tmp_path, "two")
    masked = run_masking(
        TEST_NODE_HOSTNAME="node-one.example-net.example.",
        TEST_EDGE_HOSTNAME="edge-one.example-net.example",
        TEST_OWNER_SOURCE_IPS="100.64.0.1, 100.64.0.2,\n100.64.0.3",
        TEST_SSH_KNOWN_HOSTS=f"# a comment line\nnode-one,100.64.0.9 {kind} {first}\nalias-two {kind} {second}\n",
    )
    assert masked >= {
        "node-one.example-net.example", "node-one", "example-net.example", "example-net",
        "edge-one.example-net.example", "edge-one", "100.64.0.1", "100.64.0.2", "100.64.0.3",
        "100.64.0.9", first, first_print, "alias-two", second, second_print,
        "NODE-ONE.EXAMPLE-NET.EXAMPLE", "NODE-ONE", "EXAMPLE-NET.EXAMPLE", "EXAMPLE-NET", "EDGE-ONE", "ALIAS-TWO",
    }
    assert "ssh-ed25519" not in masked


def test_a_host_key_that_cannot_be_read_fails_the_masking():
    script = step_script(deploy_steps()[MASKING], "        ")
    environment = {"PATH": os.environ["PATH"]} | dict.fromkeys(ADDRESS_SECRETS, "")
    environment["TEST_SSH_KNOWN_HOSTS"] = "node-one ssh-ed25519 AAAAnotakey"
    ran = subprocess.run(["bash", "-e", "-c", script], env=environment, capture_output=True, text=True)
    assert ran.returncode == 1
    assert "holds no readable host key" in ran.stdout


def test_masking_nothing_is_no_error():
    assert run_masking() == set()


STUB_TAILSCALE = """#!/bin/bash
echo "$*" >> "$CALLS"
case "$1" in
  status) cat "$STATUS" ;;
  ping) echo "pong from node-one (100.64.0.9) via 203.0.113.7:41641"; exit "$PING_EXIT" ;;
esac
"""


def connect(tmp_path, ping_exit="0"):
    steps = re.split(r"^    - name: ", text_of(CONNECT), flags=re.M)
    [step] = [step for step in steps if step.startswith("Resolve the host")]
    stub = tmp_path / "tailscale"
    stub.write_text(STUB_TAILSCALE)
    stub.chmod(0o755)
    (tmp_path / "status").write_text(
        '{"Peer": {"a": {"DNSName": "node-one.example.test.", "TailscaleIPs": ["100.64.0.9"]}}}'
    )
    environment = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "CALLS": str(tmp_path / "calls"),
        "STATUS": str(tmp_path / "status"),
        "PING_EXIT": ping_exit,
        "REACH_SECONDS": "0",
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_ACTION_PATH": str(ROOT / ".github/actions/remote-connect"),
        "NODE_HOSTNAME": "node-one.example.test",
        "SSH_KNOWN_HOSTS": "node-one.example.test ssh-ed25519 AAAAkey",
    }
    return subprocess.run(
        ["bash", "-c", step_script(step, "      ")], env=environment, capture_output=True, text=True, timeout=30,
    )


def test_the_resolved_address_is_masked_and_the_ping_prints_nothing(tmp_path):
    ran = connect(tmp_path)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == "::add-mask::100.64.0.9\n"
    assert (tmp_path / "remote-deploy/ssh-target").read_text() == "root@100.64.0.9"


def test_a_host_that_does_not_answer_fails_the_connection(tmp_path):
    ran = connect(tmp_path, ping_exit="1")
    assert ran.returncode == 1
    assert "203.0.113.7" not in ran.stdout + ran.stderr


def test_the_tailscale_action_pings_nothing():
    assert "ping:" not in text_of(CONNECT)
