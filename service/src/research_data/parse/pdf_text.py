import io

from pypdf import PdfReader

from research_data.domain.errors import MalformedPayload


def pdf_to_text(content: bytes) -> str:
    try:
        pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
    except Exception as error:  # pypdf raises errors of many types on a malformed file
        raise MalformedPayload("the content is not a readable PDF") from error
    return "\n\n".join(text.strip() for text in pages if text.strip())
