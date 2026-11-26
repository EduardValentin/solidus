import stat

import pytest

from research_data.fetch.workspace_files import DiskWorkspaceFiles


@pytest.fixture
def files(tmp_path) -> DiskWorkspaceFiles:
    return DiskWorkspaceFiles(tmp_path)


def test_a_file_is_replaced_with_its_text_and_nothing_else_is_left(tmp_path, files):
    (tmp_path / "report.md").write_text("old\n", encoding="utf-8")

    files.save("report.md", "new\r\nlines\n")

    assert (tmp_path / "report.md").read_bytes() == b"new\r\nlines\n"
    assert [path.name for path in tmp_path.iterdir()] == ["report.md"]


def test_the_folders_of_a_new_file_are_created(tmp_path, files):
    files.save("tickers/MINI/.raw/page.md", "text\n")

    assert (tmp_path / "tickers" / "MINI" / ".raw" / "page.md").read_text(encoding="utf-8") == "text\n"


def test_a_new_file_is_readable_by_everyone_on_the_machine(tmp_path, files):
    files.save("page.md", "text\n")

    assert stat.S_IMODE((tmp_path / "page.md").stat().st_mode) == 0o644


def test_an_existing_files_mode_is_kept(tmp_path, files):
    (tmp_path / "report.md").write_text("old\n", encoding="utf-8")
    (tmp_path / "report.md").chmod(0o600)

    files.save("report.md", "new\n")

    assert stat.S_IMODE((tmp_path / "report.md").stat().st_mode) == 0o600


def test_a_save_that_cannot_replace_the_file_leaves_it_and_no_partial_file(tmp_path, files, monkeypatch):
    (tmp_path / "page.md").write_text("kept\n", encoding="utf-8")

    def fail_to_rename(self, target):
        raise OSError("the file could not be renamed")

    monkeypatch.setattr(type(tmp_path), "replace", fail_to_rename)
    with pytest.raises(OSError, match="renamed"):
        files.save("page.md", "draft\n")
    monkeypatch.undo()

    assert (tmp_path / "page.md").read_text(encoding="utf-8") == "kept\n"
    assert [path.name for path in tmp_path.iterdir()] == ["page.md"]


def test_a_file_is_read_as_the_bytes_it_holds(tmp_path, files):
    (tmp_path / "report.md").write_bytes(b"a\r\nb\xff\n")

    assert files.read("report.md") == b"a\r\nb\xff\n"


def test_reading_what_is_not_a_regular_file_raises_file_not_found(tmp_path, files):
    (tmp_path / "folder").mkdir()

    for path in ("missing.md", "folder"):
        with pytest.raises(FileNotFoundError):
            files.read(path)


def test_the_size_is_none_unless_the_path_is_a_regular_file(tmp_path, files):
    (tmp_path / "page.md").write_bytes(b"12345")
    (tmp_path / "folder").mkdir()

    assert (files.size("page.md"), files.size("folder"), files.size("missing.md")) == (5, None, None)


def test_a_path_is_resolved_through_links_inside_the_workspace(tmp_path, files):
    (tmp_path / "real.md").write_text("x", encoding="utf-8")
    (tmp_path / "link.md").symlink_to(tmp_path / "real.md")

    assert files.resolved("link.md") == "real.md"
    assert files.resolved("a/../real.md") == "real.md"


def test_a_path_that_leaves_the_workspace_is_not_resolved(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "outside.md").write_text("x", encoding="utf-8")
    (workspace / "link.md").symlink_to(tmp_path / "outside.md")
    files = DiskWorkspaceFiles(workspace)

    assert files.resolved("link.md") is None
    assert files.resolved("../outside.md") is None
    assert files.resolved("bad\0name") is None


def test_the_files_under_a_folder_are_the_sorted_regular_files_with_the_suffix(tmp_path, files):
    (tmp_path / "tickers" / "MINI" / "notes").mkdir(parents=True)
    for name in ("tickers/MINI/b.md", "tickers/MINI/notes/a.md", "tickers/MINI/c.txt", "tickers/other.md"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "tickers" / "MINI" / "folder.md").mkdir()

    assert files.files_under("tickers/MINI", ".md") == ["tickers/MINI/b.md", "tickers/MINI/notes/a.md"]
    assert files.files_under("tickers/none", ".md") == []
