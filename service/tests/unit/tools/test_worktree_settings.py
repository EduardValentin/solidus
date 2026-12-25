import pytest

from worktree_settings import configure, copy_sec_cache, free_slot, parse_settings, Refused, taken_slots

MAIN_ENV = 'SR_SEC_USER_AGENT="Research Bot research@example.org"\n'


@pytest.fixture
def main_checkout(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    (main / ".env").write_text(MAIN_ENV)
    return main


def worktree(tmp_path, name, env=None):
    path = tmp_path / name
    path.mkdir()
    if env is not None:
        (path / ".env").write_text(env)
    return path


def settings_of(path):
    return parse_settings((path / ".env").read_text())


@pytest.mark.parametrize("taken, slot", [(set(), 0), ({0, 1}, 2), ({0, 2}, 1), ({5}, 0)])
def test_the_lowest_unused_slot_is_chosen(taken, slot):
    assert free_slot(taken) == slot


def test_either_port_takes_its_slot():
    texts = ["RESEARCH_API_PORT=8402\n", 'RESEARCH_POSTGRES_PORT="15405"\n', "# RESEARCH_API_PORT=8400\n", ""]
    assert taken_slots(texts) == {2, 5}


def test_a_new_worktree_gets_the_main_settings_and_its_own(tmp_path, main_checkout):
    first = worktree(tmp_path, "Feature.One")
    configure(main_checkout, first, [main_checkout, first])
    assert settings_of(first) == {
        "SR_SEC_USER_AGENT": "Research Bot research@example.org",
        "COMPOSE_PROJECT_NAME": "investing-research-feature-one",
        "RESEARCH_IMAGE_TAG": "investing-research-feature-one",
        "RESEARCH_API_PORT": "8400",
        "RESEARCH_POSTGRES_PORT": "15400",
        "RESEARCH_TEST_DATABASE_URL": "postgresql://research:research@localhost:15400/research_test",
    }
    assert (first / ".env").stat().st_mode & 0o777 == 0o600


def test_a_second_worktree_takes_the_next_slot(tmp_path, main_checkout):
    first, second = worktree(tmp_path, "first"), worktree(tmp_path, "second")
    everyone = [main_checkout, first, second]
    configure(main_checkout, first, everyone)
    configure(main_checkout, second, everyone)
    assert settings_of(second)["RESEARCH_API_PORT"] == "8401"


def test_running_again_changes_nothing(tmp_path, main_checkout):
    first = worktree(tmp_path, "first")
    configure(main_checkout, first, [main_checkout, first])
    written = (first / ".env").read_text()
    configure(main_checkout, first, [main_checkout, first])
    assert (first / ".env").read_text() == written


def test_an_existing_file_keeps_its_content(tmp_path, main_checkout):
    first = worktree(tmp_path, "first", "SR_YEARS_OF_HISTORY=3")
    configure(main_checkout, first, [main_checkout, first])
    assert (first / ".env").read_text().startswith("SR_YEARS_OF_HISTORY=3\nCOMPOSE_PROJECT_NAME=")


def test_ports_copied_from_the_main_checkout_are_not_the_worktrees_own(tmp_path, main_checkout):
    shared = MAIN_ENV + "RESEARCH_API_PORT=8400\nRESEARCH_POSTGRES_PORT=15400\n"
    (main_checkout / ".env").write_text(shared)
    first = worktree(tmp_path, "first", shared)
    configure(main_checkout, first, [main_checkout, first])
    assert settings_of(first)["RESEARCH_API_PORT"] == "8401"


def test_the_main_checkout_is_left_alone(main_checkout):
    assert "main checkout" in configure(main_checkout, main_checkout, [main_checkout])
    assert (main_checkout / ".env").read_text() == MAIN_ENV


def test_a_missing_main_env_is_refused(tmp_path, main_checkout):
    (main_checkout / ".env").unlink()
    first = worktree(tmp_path, "first")
    with pytest.raises(Refused, match=".env.example"):
        configure(main_checkout, first, [main_checkout, first])
    assert not (first / ".env").exists()


def test_the_sec_cache_is_copied_once(tmp_path, main_checkout):
    cached = main_checkout / ".raw" / "sec" / "filing.json"
    cached.parent.mkdir(parents=True)
    cached.write_text("{}")
    first = worktree(tmp_path, "first")
    assert copy_sec_cache(main_checkout, first)
    assert (first / ".raw" / "sec" / "filing.json").read_text() == "{}"
    assert not copy_sec_cache(main_checkout, first)
