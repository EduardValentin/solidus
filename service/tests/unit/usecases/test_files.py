import stat

import pytest

from research_data.usecases.files import replace_with, written_beside


def test_a_file_is_replaced_with_its_text_and_mode_and_nothing_else_is_left(tmp_path):
    target = tmp_path / "report.md"
    target.write_text("old\n", encoding="utf-8")

    replace_with(target, "new\r\nlines\n", 0o600)

    assert target.read_bytes() == b"new\r\nlines\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert [path.name for path in tmp_path.iterdir()] == ["report.md"]


def test_a_draft_that_is_never_renamed_is_removed_and_the_target_is_untouched(tmp_path):
    target = tmp_path / "page.md"
    target.write_text("kept\n", encoding="utf-8")

    with pytest.raises(RuntimeError), written_beside(target, "draft\n", 0o644) as draft:
        assert draft.parent == tmp_path and draft.read_text(encoding="utf-8") == "draft\n"
        assert stat.S_IMODE(draft.stat().st_mode) == 0o644
        raise RuntimeError("the database refused")

    assert target.read_text(encoding="utf-8") == "kept\n"
    assert [path.name for path in tmp_path.iterdir()] == ["page.md"]
