from datetime import date, datetime

import pytest

from research_data.domain.records import Company, LineItemValue
from research_data.domain.tickers import InvalidTicker
from research_data.store.sqlite_storage import SqliteStorage
from research_data.usecases.errors import NotAResearchDatabase, UnknownColumn, UnknownTable

COLLECTED_AT = datetime(2026, 11, 19, 9, 30)
REFUSAL = "this file is not a readable research database: tickers/NKE/NKE.sqlite"


@pytest.fixture
def storage(tmp_path):
    return SqliteStorage(tmp_path)


def collected(storage, subject="NKE"):
    store = storage.open(subject)
    store.upsert_company(Company(subject, "0000320187", f"{subject} Inc", "--05-31"), "subject", COLLECTED_AT)
    store.replace_values(subject, [LineItemValue("revenue", "FY", 2026, None, date(2026, 5, 31), 46_398e6,
                                                 "resolved", None, "")])
    store.close()


def test_a_database_lives_under_the_subjects_folder(storage, tmp_path):
    collected(storage, "nke")
    assert (tmp_path / "tickers" / "NKE" / "NKE.sqlite").is_file()


def test_a_subject_is_held_only_once_its_database_exists(storage):
    assert not storage.holds("NKE")
    collected(storage)
    assert storage.holds("nke")


@pytest.mark.parametrize("text", ["../X", "NK E", ""])
def test_an_invalid_subject_is_refused(storage, text):
    with pytest.raises(InvalidTicker):
        storage.open(text)
    with pytest.raises(InvalidTicker):
        storage.holds(text)


def test_a_file_that_is_not_a_database_is_refused_with_the_relative_path(storage, tmp_path):
    path = tmp_path / "tickers" / "NKE" / "NKE.sqlite"
    path.parent.mkdir(parents=True)
    path.write_text("<<<<<<< HEAD\n")
    with pytest.raises(NotAResearchDatabase, match=f"^{REFUSAL}$"):
        storage.open("NKE")
    with pytest.raises(NotAResearchDatabase, match=f"^{REFUSAL}$"):
        storage.open_read_only("NKE")


def test_opening_read_only_does_not_create_a_database(storage, tmp_path):
    with pytest.raises(Exception):
        storage.open_read_only("NKE")
    assert not (tmp_path / "tickers").exists()


def test_the_subjects_are_the_sorted_valid_tickers_with_a_database_of_their_own_name(storage, tmp_path):
    for subject in ("NKE", "BRK-B", "AAPL"):
        collected(storage, subject)
    (tmp_path / "tickers" / "lower").mkdir()
    (tmp_path / "tickers" / "lower" / "lower.sqlite").write_bytes(b"x")
    (tmp_path / "tickers" / "OTHER").mkdir()
    (tmp_path / "tickers" / "OTHER" / "elsewhere.sqlite").write_bytes(b"x")
    (tmp_path / "tickers" / "NOTES.sqlite").write_bytes(b"x")
    assert storage.subjects() == ["AAPL", "BRK-B", "NKE"]


def test_there_are_no_subjects_before_anything_was_collected(storage):
    assert storage.subjects() == []


def test_the_raw_rows_are_those_of_the_stores_table(storage):
    collected(storage)
    [row] = storage.rows("NKE", "income_statement", "NKE", {"fiscal_year": 2026})
    assert (row["line_item"], row["value"]) == ("revenue", 46_398e6)
    assert storage.rows("NKE", "income_statement", None, {"fiscal_year": 2025}) == []


def test_a_raw_read_names_an_unknown_column_and_an_unknown_table(storage):
    collected(storage)
    with pytest.raises(UnknownColumn, match="^income_statement has no column nope$"):
        storage.rows("NKE", "income_statement", None, {"nope": 1})
    with pytest.raises(UnknownTable, match="^nope is not a table; use one of"):
        storage.check_table("nope")


def test_a_raw_read_leaves_the_file_as_it_was(storage, tmp_path):
    collected(storage)
    path = tmp_path / "tickers" / "NKE" / "NKE.sqlite"
    before = path.read_bytes()
    storage.rows("NKE", "companies", None, {})
    assert path.read_bytes() == before
