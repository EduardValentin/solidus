import stat
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from database_states import a_writer_holding_the_lock
from pdf_pages import a_pdf
from research_data.domain.records import Company
from research_data.fetch.web_source import WebPage
from research_data.store.sqlite_store import SqliteStore
from research_data.usecases.web_documents import save_web_document

URL = "https://investor.mini.example.com/q4-2025-call"
SAVED_URL = "https://investor.mini.example.com/transcripts/q4-2025"
PATH = "tickers/MINI/.raw/documents/MINI/web/q4-2025-call.md"
SAVED_AT = "2026-11-19T12:00:00+00:00"
SENTENCE = "Operator: Welcome to the fourth quarter call, where revenue grew to $12.5 billion this year."
CALL = f"<html><head><title>Q4 call</title></head><body>{''.join(f'<p>{SENTENCE}</p>' for _ in range(5))}</body></html>"
CALL_TEXT = "\n\n".join([SENTENCE] * 5)


def publish(context, content, content_type="text/html; charset=utf-8", url=URL, saved_url=SAVED_URL):
    context.web.pages[url] = WebPage(saved_url, content_type, content)


def save(context, **overrides):
    arguments = {"subject": "MINI", "ticker": "MINI", "url": URL, "name": "q4-2025-call"} | overrides
    return save_web_document(context, **arguments)


def documents(context):
    with closing(context.store("MINI")) as store:
        return store.rows("documents", "MINI")


def refused(reason):
    return {"saved": False, "reason": reason, "path": None, "words": 0}


def test_a_subject_that_was_never_collected_is_refused_and_nothing_is_written(sqlite_collected_mini):
    publish(sqlite_collected_mini, CALL.encode())

    assert save(sqlite_collected_mini, subject="TYPO") == refused("TYPO has not been collected")
    assert not (sqlite_collected_mini.workspace / "tickers" / "TYPO").exists()


def test_a_database_without_its_subject_is_refused_as_not_collected(sqlite_collected_mini):
    with closing(sqlite_collected_mini.store("PEER")) as store:
        store.upsert_company(Company("ZED", "0000000002", "Zed", "--12-31"), "peer", datetime(2026, 11, 19, tzinfo=UTC))
    publish(sqlite_collected_mini, CALL.encode())

    assert save(sqlite_collected_mini, subject="PEER", ticker="PEER") == refused("PEER has not been collected")
    assert not (sqlite_collected_mini.workspace / "tickers" / "PEER" / ".raw").exists()


def test_a_page_is_saved_as_text_and_the_answer_holds_no_text(sqlite_collected_mini):
    publish(sqlite_collected_mini, CALL.encode())
    answer = save(sqlite_collected_mini, ticker="mini")
    assert answer == {"saved": True, "reason": None, "path": PATH, "words": 75}
    assert (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8") == CALL_TEXT
    assert documents(sqlite_collected_mini) == [{
        "ticker": "MINI", "kind": "web", "accession": "", "period_end": None, "path": PATH,
        "url": SAVED_URL, "saved_at": SAVED_AT}]


def test_a_plain_text_page_is_saved_as_its_lines(sqlite_collected_mini):
    lines = [f"Speaker {n}: {SENTENCE} <not a tag> & more" for n in range(3)]
    publish(sqlite_collected_mini, "\r\n".join(lines).encode("utf-8"), "text/plain; charset=utf-8")
    assert save(sqlite_collected_mini) == {"saved": True, "reason": None, "path": PATH, "words": 66}
    assert (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8").splitlines() == lines


def test_a_plain_text_page_is_read_in_its_declared_character_set(sqlite_collected_mini):
    text = "\n".join([f"Caf\u00e9 line {n}: {SENTENCE}" for n in range(4)])
    publish(sqlite_collected_mini, text.encode("latin-1"), "text/plain; charset=ISO-8859-1")
    assert save(sqlite_collected_mini)["saved"] is True
    assert (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8") == text


@pytest.mark.parametrize("content_type", ["application/pdf", "application/octet-stream"])
def test_a_pdf_is_saved_as_text(sqlite_collected_mini, content_type):
    publish(sqlite_collected_mini, a_pdf(" ".join([SENTENCE] * 3), " ".join([SENTENCE] * 2)), content_type)
    assert save(sqlite_collected_mini) == {"saved": True, "reason": None, "path": PATH, "words": 75}
    text = (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8")
    assert text.count("revenue grew to $12.5 billion") == 5


def test_a_pdf_sentence_split_over_two_lines_is_saved_on_one_line(sqlite_collected_mini):
    lines = ["Operator: we are going to continue to take it 90", "days at a time for now, said the chief executive."]
    publish(sqlite_collected_mini, a_pdf("\n".join(lines), " ".join([SENTENCE] * 4)), "application/pdf")
    assert save(sqlite_collected_mini)["saved"] is True
    text = (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8")
    assert "we are going to continue to take it 90 days at a time for now" in text


def test_two_pdf_paragraphs_separated_by_a_blank_line_stay_two_paragraphs(sqlite_collected_mini):
    first, second = " ".join([SENTENCE] * 2), " ".join([SENTENCE] * 3)
    publish(sqlite_collected_mini, a_pdf(f"{first}\n  \n{second}"), "application/pdf")
    assert save(sqlite_collected_mini)["saved"] is True
    assert (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8") == f"{first}\n\n{second}"


def test_saving_again_replaces_the_file_and_the_row(sqlite_collected_mini):
    publish(sqlite_collected_mini, CALL.encode())
    save(sqlite_collected_mini)
    second = CALL.replace("fourth", "final")
    publish(sqlite_collected_mini, second.encode(), saved_url="https://investor.mini.example.com/q4-2025-final")
    assert save(sqlite_collected_mini)["saved"] is True
    assert "final quarter" in (sqlite_collected_mini.workspace / PATH).read_text(encoding="utf-8")
    assert [(row["path"], row["url"]) for row in documents(sqlite_collected_mini)] == [
        (PATH, "https://investor.mini.example.com/q4-2025-final")]


@pytest.mark.parametrize("content, content_type, reason", [
    (b"\x89PNG\r\n\x1a\n" + b"0" * 100, "image/png", "the page is not text or a PDF"),
    (CALL.encode(), "application/json", "the page is not text or a PDF"),
    (CALL.encode(), "", "the page is not text or a PDF"),
    (b"<html><body><p>Please sign in to continue.</p><script>app()</script></body></html>", "text/html",
     "the page holds almost no text"),
    (b"%PDF-1.7 broken", "application/pdf", "the content is not a readable PDF"),
])
def test_an_image_or_an_almost_empty_page_is_refused_and_nothing_is_saved(sqlite_collected_mini, content, content_type,
                                                                        reason):
    publish(sqlite_collected_mini, content, content_type)
    assert save(sqlite_collected_mini) == refused(reason)
    assert not (sqlite_collected_mini.workspace / PATH).exists()
    assert documents(sqlite_collected_mini) == []


@pytest.mark.parametrize("name", ["../x", "a/b", "", "call 4", "call_4", "/etc/passwd", "a\\b", "q4.md\n"])
def test_a_name_that_is_not_a_plain_file_name_is_refused(sqlite_collected_mini, name):
    publish(sqlite_collected_mini, CALL.encode())
    assert save(sqlite_collected_mini, name=name) == refused(
        "name must be a plain file name of letters, digits, dots and dashes")
    assert not (sqlite_collected_mini.workspace / "tickers" / "MINI" / ".raw" / "documents" / "MINI" / "web").exists()


def test_an_unreachable_page_is_refused_with_the_reason(sqlite_collected_mini):
    assert save(sqlite_collected_mini, url="https://investor.mini.example.com/missing") == refused("the site answered 404")
    assert documents(sqlite_collected_mini) == []


@pytest.mark.parametrize("overrides, reason", [
    ({"subject": "MINI!"}, "MINI! is not a valid ticker symbol"),
    ({"ticker": ""}, " is not a valid ticker symbol"),
    ({"url": None}, "url must be text"),
    ({"name": 4}, "name must be text"),
])
def test_an_invalid_argument_is_refused(collected_mini, overrides, reason):
    publish(collected_mini, CALL.encode())
    assert save(collected_mini, **overrides) == refused(reason)


def test_a_save_the_database_refuses_leaves_the_earlier_file_and_row(sqlite_collected_mini, short_lock_timeout,
                                                                    monkeypatch):
    publish(sqlite_collected_mini, CALL.encode())
    save(sqlite_collected_mini)
    saved = (sqlite_collected_mini.workspace / PATH).read_bytes()
    rows = documents(sqlite_collected_mini)
    publish(sqlite_collected_mini, CALL.replace("fourth", "final").encode(),
            saved_url="https://investor.mini.example.com/q4-2025-final")
    add_document = SqliteStore.add_document

    def add_document_while_locked(store, *args, **kwargs):
        with a_writer_holding_the_lock(sqlite_collected_mini.database_path("MINI")):
            add_document(store, *args, **kwargs)

    monkeypatch.setattr(SqliteStore, "add_document", add_document_while_locked)
    answer = save(sqlite_collected_mini)
    assert answer["saved"] is False and answer["reason"] and answer["path"] is None
    assert (sqlite_collected_mini.workspace / PATH).read_bytes() == saved
    assert documents(sqlite_collected_mini) == rows
    assert [file.name for file in (sqlite_collected_mini.workspace / PATH).parent.iterdir()] == ["q4-2025-call.md"]


def test_a_saved_page_can_be_read_by_everyone_on_the_machine(sqlite_collected_mini):
    publish(sqlite_collected_mini, CALL.encode())
    save(sqlite_collected_mini)
    assert stat.S_IMODE((sqlite_collected_mini.workspace / PATH).stat().st_mode) == 0o644


def test_a_rename_that_fails_leaves_the_earlier_file_and_row(sqlite_collected_mini, monkeypatch):
    publish(sqlite_collected_mini, CALL.encode())
    save(sqlite_collected_mini)
    saved = (sqlite_collected_mini.workspace / PATH).read_bytes()
    rows = documents(sqlite_collected_mini)
    publish(sqlite_collected_mini, CALL.replace("fourth", "final").encode(),
            saved_url="https://investor.mini.example.com/q4-2025-final")

    def fail_to_rename(self, target):
        raise OSError("the file could not be renamed")

    monkeypatch.setattr(Path, "replace", fail_to_rename)
    assert save(sqlite_collected_mini) == refused("the file could not be renamed")
    monkeypatch.undo()
    assert (sqlite_collected_mini.workspace / PATH).read_bytes() == saved
    assert documents(sqlite_collected_mini) == rows
    assert [file.name for file in (sqlite_collected_mini.workspace / PATH).parent.iterdir()] == ["q4-2025-call.md"]
