from pydantic import BaseModel


class Address(BaseModel):
    company: str
    source: str
    name: str
    period_type: str


class EntryText(BaseModel):
    what: str
    why_it_matters: str | None
    watch_out: str | None


class FormulaInput(BaseModel):
    name: str
    label: str
    unit: str
    value: float | None
    status: str
    counted_as_zero: bool
    text: str


class Formula(BaseModel):
    text: str
    fiscal_year: int
    fiscal_quarter: int | None
    inputs: list[FormulaInput]
    result: float
    result_text: str


class YearValue(BaseModel):
    value: float
    fiscal_year: int
    text: str


class History(BaseModel):
    period_type: str
    periods: int
    lowest: YearValue
    highest: YearValue
    latest: YearValue
    median: float
    median_text: str
    position: str


class PeerValue(BaseModel):
    company: str
    name: str
    value: float | None
    fiscal_year: int | None
    text: str | None
    missing: str | None


class ExplainedFigure(BaseModel):
    address: Address
    label: str
    unit: str
    entry: EntryText | None
    formula: Formula | None
    history: History | None
    peers: list[PeerValue]


class ListedEntry(EntryText):
    key: str
    label: str | None


class ExplanationList(BaseModel):
    kind: str
    entries: list[ListedEntry]
    more: int
