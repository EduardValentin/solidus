from solidus.collection.ports.facade import UnknownTicker
from solidus.companies.ports.facade import LoadRefused, NotFound
from solidus.companies.usecases.company_ports import CompanyPorts, writing_company
from solidus.kernel.facade import Company, KnownCompany

ANNUAL_REPORT_FORM = "10-K"


def admit(ports: CompanyPorts, ticker: str) -> KnownCompany:
    company = _company_the_sec_lists(ports, ticker)
    with writing_company(ports, ticker) as store:
        store.register_company(company)
        return store.known_company(ticker)


def _company_the_sec_lists(ports: CompanyPorts, ticker: str) -> Company:
    try:
        cik, _ = ports.parser.find_company(ports.sec.company_tickers(), ticker)
    except UnknownTicker:
        raise NotFound(f"{ticker} is not a ticker the SEC lists") from None
    submissions = ports.sec.submissions(cik)
    if not any(filing.form == ANNUAL_REPORT_FORM for filing in ports.parser.parse_filings(submissions)):
        raise LoadRefused(f"{ticker} files no US GAAP annual report")
    return ports.parser.parse_company(submissions, ticker)
