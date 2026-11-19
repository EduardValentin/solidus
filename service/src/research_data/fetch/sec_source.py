import json
from datetime import timedelta
from typing import Protocol

from research_data.fetch.sec_http import SecHttp
from research_data.parse.sec_json import MalformedPayload

DAILY = timedelta(hours=24)


class SecSource(Protocol):
    def company_tickers(self) -> dict: ...
    def submissions(self, cik: str) -> dict: ...
    def submissions_page(self, name: str) -> dict: ...
    def company_facts(self, cik: str) -> dict: ...
    def filing_index(self, cik: str, accession: str) -> dict: ...
    def filing_file(self, cik: str, accession: str, name: str) -> bytes: ...


def _filing_folder(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}"


class HttpSecSource:
    def __init__(self, http: SecHttp) -> None:
        self._http = http

    def company_tickers(self) -> dict:
        return self._json("https://www.sec.gov/files/company_tickers.json", DAILY, "ticker list")

    def submissions(self, cik: str) -> dict:
        return self._json(f"https://data.sec.gov/submissions/CIK{cik}.json", DAILY, "submissions")

    def submissions_page(self, name: str) -> dict:
        return self._json(f"https://data.sec.gov/submissions/{name}", DAILY, "submissions")

    def company_facts(self, cik: str) -> dict:
        return self._json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", DAILY, "company facts")

    def filing_index(self, cik: str, accession: str) -> dict:
        return self._json(f"{_filing_folder(cik, accession)}/index.json", None, "filing index")

    def filing_file(self, cik: str, accession: str, name: str) -> bytes:
        return self._http.get(f"{_filing_folder(cik, accession)}/{name}", None)

    def _json(self, url: str, max_age: timedelta | None, endpoint: str) -> dict:
        try:
            return json.loads(self._http.get(url, max_age))
        except ValueError:
            raise MalformedPayload(f"{endpoint} payload is not valid JSON") from None
