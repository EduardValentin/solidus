import gzip
import json
from datetime import date
from pathlib import Path

from solidus.kernel.records import PriceQuote, Split
from solidus.collection.ports.sources import SecUnavailable, WebPage, WebUnavailable


class FakeSecSource:
    def __init__(self, fixtures: Path) -> None:
        self.fixtures = fixtures
        self.fail_on: set[str] = set()

    def filing_url(self, cik: str, accession: str, name: str) -> str:
        return f"https://example.org/{cik}/{accession}/{name}"

    def company_tickers(self) -> dict:
        return json.loads(self._read(self.fixtures, "company_tickers.json"))

    def submissions(self, cik: str) -> dict:
        return json.loads(self._read(self.fixtures, "submissions.json"))

    def submissions_page(self, name: str) -> dict:
        return json.loads(self._read(self.fixtures, name))

    def company_facts(self, cik: str) -> dict:
        return json.loads(self._read(self.fixtures, "company_facts.json"))

    def filing_index(self, cik: str, accession: str) -> dict:
        return json.loads(self._read(self.fixtures / accession, "index.json"))

    def filing_file(self, cik: str, accession: str, name: str) -> bytes:
        return self._read(self.fixtures / accession, name)

    def _read(self, folder: Path, name: str) -> bytes:
        if name in self.fail_on:
            raise SecUnavailable(503, name)
        if (folder / name).exists():
            return (folder / name).read_bytes()
        if (folder / f"{name}.gz").exists():
            return gzip.decompress((folder / f"{name}.gz").read_bytes())
        raise SecUnavailable(404, name)


def edit_recent_filings(fixtures: Path, *, drop: tuple[str, ...] = (), add: tuple[dict, ...] = ()) -> None:
    path = fixtures / "submissions.json"
    submissions = json.loads(path.read_text())
    recent = submissions["filings"]["recent"]
    kept = [i for i, accession in enumerate(recent["accessionNumber"]) if accession not in drop]
    for column, values in recent.items():
        recent[column] = [values[i] for i in kept] + [filing[column] for filing in add]
    path.write_text(json.dumps(submissions))


class FakePriceSource:
    def __init__(self, close: float = 100.0, as_of: date = date(2026, 11, 18),
                 splits: tuple[Split, ...] = ()) -> None:
        self._quote = PriceQuote(as_of, close, "fake")
        self._splits = list(splits)

    def daily_closes(self, ticker: str) -> list[PriceQuote]:
        return [self.latest_close(ticker)]

    def latest_close(self, ticker: str) -> PriceQuote:
        return self._quote

    def splits(self, ticker: str) -> list[Split]:
        return list(self._splits)


class FakeWebSource:
    def __init__(self) -> None:
        self.pages: dict[str, WebPage] = {}

    def fetch(self, url: str) -> WebPage:
        if url not in self.pages:
            raise WebUnavailable("the site answered 404")
        return self.pages[url]
