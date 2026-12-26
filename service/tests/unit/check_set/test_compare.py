import json
from pathlib import Path

import pytest

from check_set.compare import main, report

FIXTURES = Path(__file__).parents[2] / "fixtures" / "check_set"


def result_file(name="baseline.json"):
    return json.loads((FIXTURES / name).read_text())


def compared(**changed):
    baseline, result = result_file(), result_file()
    result["companies"]["NKE"].update(changed)
    return report(baseline, result)


def sections(**changed):
    return {**result_file()["companies"]["NKE"]["sections"], **changed}


def test_a_changed_level_is_listed_and_exits_1():
    levels = {"statement:income_statement": "concern", "statement:balance_sheet": "watch"}

    text, code = compared(judgments=levels)

    assert "judgment statement:income_statement: fine, now concern" in text
    assert "statement:balance_sheet" not in text
    assert code == 1


def test_a_section_that_stopped_passing_is_listed_and_exits_1():
    text, code = compared(sections=sections(business="reported", risks="missing"))

    assert "section business: at_once, now reported" in text
    assert "section risks: after_one_fix, now missing" in text
    assert code == 1


def test_a_section_that_needed_one_more_fix_does_not_fail():
    text, code = compared(sections=sections(business="after_two_fixes"))

    assert "section business" not in text
    assert code == 0


def test_price_and_duration_are_two_figures_and_never_fail():
    usage = [{**result_file()["companies"]["NKE"]["usage"][0], "input_tokens": 9000},
             {"model": "claude-haiku-5-5", "input_tokens": 1, "output_tokens": 2,
              "cache_read_tokens": 3, "cache_write_tokens": 4}]

    text, code = compared(estimated_usd=40.0, duration_seconds=None, usage=usage)

    assert "estimated price: 4.25 and 40.00" in text
    assert "duration in seconds: 2550 and none" in text
    assert "claude-sonnet-5-6 input tokens: 1000 and 9000" in text
    assert "claude-haiku-5-5 cache write tokens: none and 4" in text
    assert code == 0


def test_a_quarter_in_one_file_only_is_named_and_not_compared():
    text, code = report(result_file(), result_file("result.json"))

    assert "section calls/FY2025Q4: only in the baseline" in text
    assert "section calls/FY2026Q2: only in the result" in text
    assert "section calls/FY2025Q4: at_once, now" not in text
    assert code == 1


def test_changed_agent_files_are_named():
    result = result_file()
    result["agent_files"] = {"judgment-analyst.md": "a2", "research-writer.md": "c1"}

    text, code = report(result_file(), result)

    assert "agent file judgment-analyst.md: changed" in text
    assert "agent file research-writer.md: added" in text
    assert "agent file shared/writing-guide.md: removed" in text
    assert code == 0


def test_a_company_without_a_finished_run_is_left_out():
    result = result_file("result.json")
    result["companies"]["NKE"]["status"] = "budget_reached"
    baseline = result_file()
    baseline["companies"]["COST"] = baseline["companies"]["NKE"]

    text, code = report(baseline, result, "base.json", "new.json")

    assert "NKE has no finished run in new.json; it is left out of the comparison" in text
    assert "COST has no finished run in new.json; it is left out of the comparison" in text
    assert "judgment statement" not in text
    assert code == 0


def test_a_missing_baseline_exits_2_with_the_sentence(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("check_set.compare.BASELINE", tmp_path / "baseline.json")

    code = main([str(FIXTURES / "result.json")])

    assert code == 2
    assert capsys.readouterr().err == (
        "tools/check_set/baseline.json does not exist; copy a result file there and commit it\n")


def test_a_file_that_is_no_result_exits_2_with_the_sentence(tmp_path, capsys):
    other = tmp_path / "other.json"
    for content in (None, "not json", '{"format": 2, "companies": {}}', '{"format": 1}', "[]"):
        if content is not None:
            other.write_text(content)

        code = main([str(other), "--baseline", str(FIXTURES / "baseline.json")])

        assert code == 2
        assert capsys.readouterr().err == f"{other} is not a check-set result of format 1\n"


@pytest.mark.parametrize("companies", [
    {"NKE": {"status": "completed"}},
    {"NKE": []},
    [],
])
def test_a_malformed_file_of_the_format_exits_2_with_the_sentence(tmp_path, capsys, companies):
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"format": 1, "agent_files": {}, "companies": companies}))

    code = main([str(other), "--baseline", str(FIXTURES / "baseline.json")])

    assert code == 2
    assert capsys.readouterr().err == f"{other} is not a check-set result of format 1\n"


def test_the_command_prints_the_comparison_and_returns_its_code(capsys):
    code = main([str(FIXTURES / "result.json"), "--baseline", str(FIXTURES / "baseline.json")])

    assert code == 1
    assert "section business: at_once, now reported" in capsys.readouterr().out
