from contextlib import closing
from datetime import date

import pytest

from solidus.collection.ports.facade import CompanyDocumentRefused
from solidus.collection.usecases.facade import company_document
from solidus.kernel.facade import CompanyDocument

PATH = "NKE/press.md"


def test_a_company_document_comes_with_its_text_and_saved_kind(context_mini):
    context_mini.files.save(PATH, "Revenues rose.")
    with closing(context_mini.store()) as store:
        store.add_document("NKE", "press_release", "0000320187-26-000001", date(2026, 5, 31), PATH)

    assert company_document(context_mini, "NKE", PATH) == CompanyDocument(PATH, "Revenues rose.", "press_release")


def test_a_file_with_no_saved_row_has_no_kind(context_mini):
    context_mini.files.save(PATH, "Revenues rose.")

    assert company_document(context_mini, "NKE", PATH).kind is None


def test_a_document_of_another_company_is_refused(context_mini):
    context_mini.files.save("ADDYY/press.md", "Revenues rose.")

    with pytest.raises(CompanyDocumentRefused, match="not under the company's documents folder"):
        company_document(context_mini, "NKE", "ADDYY/press.md")
