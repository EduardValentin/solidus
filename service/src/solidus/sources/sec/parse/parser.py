from solidus.sources.sec.parse.viewer import filing_html
from solidus.sources.sec.parse.annual_report import split_annual_report
from solidus.sources.sec.parse.filing_index import locate_files, parse_document_list, parse_summary
from solidus.sources.sec.parse.form4 import parse_form4, parse_form4_issuer
from solidus.sources.sec.parse.sec_json import (
    find_company,
    listed_companies,
    older_pages,
    parse_company,
    parse_company_facts,
    parse_filings,
    parse_reported_fiscal_years,
)
from solidus.sources.sec.parse.xbrl_instance import inline_labels, parse_instance
from solidus.sources.sec.parse.xbrl_linkbases import (
    parse_calculation,
    parse_label_roles,
    parse_labels,
    parse_presentation,
)


class SecParser:
    filing_html = staticmethod(filing_html)
    find_company = staticmethod(find_company)
    listed_companies = staticmethod(listed_companies)
    parse_company = staticmethod(parse_company)
    parse_filings = staticmethod(parse_filings)
    older_pages = staticmethod(older_pages)
    parse_company_facts = staticmethod(parse_company_facts)
    parse_reported_fiscal_years = staticmethod(parse_reported_fiscal_years)
    locate_files = staticmethod(locate_files)
    parse_summary = staticmethod(parse_summary)
    parse_document_list = staticmethod(parse_document_list)
    parse_labels = staticmethod(parse_labels)
    parse_label_roles = staticmethod(parse_label_roles)
    parse_presentation = staticmethod(parse_presentation)
    parse_calculation = staticmethod(parse_calculation)
    parse_instance = staticmethod(parse_instance)
    inline_labels = staticmethod(inline_labels)
    parse_form4 = staticmethod(parse_form4)
    parse_form4_issuer = staticmethod(parse_form4_issuer)
    split_annual_report = staticmethod(split_annual_report)
