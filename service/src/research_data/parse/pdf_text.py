import io
import re

from pypdf import PdfReader

from research_data.domain.errors import MalformedPayload

PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


def pdf_to_text(content: bytes) -> str:
    try:
        pages = [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]
    except Exception as error:  # pypdf raises errors of many types on a malformed file
        raise MalformedPayload("the content is not a readable PDF") from error
    paragraphs = (PARAGRAPH_BREAK.split(text.strip()) for text in pages)
    return "\n\n".join(" ".join(paragraph.split()) for page in paragraphs for paragraph in page if paragraph)
