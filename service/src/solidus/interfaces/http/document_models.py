from pydantic import BaseModel


class DocumentView(BaseModel):
    html: str | None
    url: str | None
    fiscal_year: int | None


class ListedDocument(BaseModel):
    path: str
    kind: str
    period_end: str | None
    url: str | None
    saved_at: str | None
    lines: int | None


class DocumentList(BaseModel):
    documents: list[ListedDocument]
    more: int


class FoundPassage(BaseModel):
    path: str
    line: int
    text: str
    before: str
    after: str


class DocumentPassages(BaseModel):
    passages: list[FoundPassage]
    more: int | str


class DocumentLine(BaseModel):
    line: int
    text: str
    cut: bool


class DocumentLines(BaseModel):
    path: str
    from_line: int
    to_line: int
    total_lines: int
    lines: list[DocumentLine]
    left_out: int
