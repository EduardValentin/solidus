LINE_ITEM_NAMES = {
    "revenue": "Revenue",
    "net_income": "Net income",
    "gross_profit": "Gross profit",
    "cost_of_revenue": "Cost of revenue",
    "operating_income": "Operating income",
    "cfo": "Cash flow from operations",
    "capex": "Capital expenditures",
    "cash": "Cash and cash equivalents",
    "long_term_debt": "Long-term debt",
    "current_debt": "Current debt",
    "diluted_shares": "Diluted shares (millions)",
    "sbc": "Stock-based compensation",
    "buybacks": "Share repurchases",
    "dividends_paid": "Dividends paid",
    "depreciation_amortization": "Depreciation and amortization",
    "interest_expense": "Interest expense",
    "pretax_income": "Income before income taxes",
    "income_tax_expense": "Income tax expense",
    "nonoperating_income": "Non-operating income",
    "sales_marketing": "Sales and marketing",
    "research_development": "Research and development",
    "general_admin": "General and administrative",
    "selling_general_admin": "Selling, general and administrative",
    "total_assets": "Total assets",
    "total_liabilities": "Total liabilities",
    "book_equity": "Shareholders' equity",
    "short_term_investments": "Short-term investments",
    "receivables": "Receivables",
    "accounts_payable": "Accounts payable",
    "deferred_revenue": "Deferred revenue",
    "goodwill": "Goodwill",
    "intangibles": "Intangible assets",
    "acquisitions": "Acquisitions",
    "debt_issued": "Debt issued",
    "debt_repaid": "Debt repaid",
    "shares_outstanding": "Shares outstanding (millions)",
    "inventory": "Inventory",
    "ppe_net": "Property, plant and equipment",
    "operating_lease_assets": "Operating lease assets",
    "total_current_assets": "Total current assets",
    "total_current_liabilities": "Total current liabilities",
    "total_liabilities_and_equity": "Total liabilities and equity",
    "other_assets": "Other assets",
    "other_liabilities": "Other liabilities",
    "other_equity": "Other equity",
}

_GROWTH_SUBJECTS = {
    "revenue": "Revenue",
    "operating_income": "Operating income",
    "net_income": "Net income",
    "eps": "Earnings per diluted share",
    "fcf": "Free cash flow",
}

_GROWTH_PHRASES = {
    "growth_pct": "growth against the prior year",
    "growth_3y_pct": "compound annual growth over 3 years",
    "growth_5y_pct": "compound annual growth over 5 years",
    "growth_window_pct": "compound annual growth over all stored years",
}

_OWN_METRIC_NAMES = {
    "gross_margin_pct": "Gross margin (gross profit as a share of revenue)",
    "operating_margin_pct": "Operating margin (operating income as a share of revenue)",
    "net_margin_pct": "Net margin (net income as a share of revenue)",
    "ebitda": "EBITDA",
    "ebitda_margin_pct": "EBITDA margin (EBITDA as a share of revenue)",
    "effective_tax_rate_pct": "Effective tax rate (income tax as a share of income before tax)",
    "nopat": "Operating profit after tax",
    "total_debt": "Total debt",
    "net_debt": "Net debt",
    "invested_capital": "Invested capital",
    "balance_sheet_gap": "Balance sheet gap (assets less liabilities and equity)",
    "fcf": "Free cash flow",
    "fcf_margin_pct": "Free cash flow margin (free cash flow as a share of revenue)",
    "sbc_pct_of_revenue": "Stock-based compensation (as a share of revenue)",
    "eps": "Diluted earnings per share (US dollars)",
    "fcf_per_share": "Free cash flow per diluted share (US dollars)",
    "book_value_per_diluted_share": "Book value per diluted share (US dollars)",
    "net_debt_to_ebitda": "Net debt to EBITDA (times)",
    "ebitda_to_interest": "EBITDA to interest expense (times)",
    "roic_pct": "Return on invested capital (operating profit after tax as a share of invested capital)",
    "roe_pct": "Return on equity (net income as a share of shareholders' equity)",
    "fcf_conversion_pct": "Free cash flow conversion (free cash flow as a share of net income)",
    "cfo_to_net_income": "Cash flow from operations to net income (times)",
    "dso_days": "Days of sales outstanding (receivables in days of revenue)",
    "dpo_days": "Days of payables outstanding (payables in days of cost of revenue)",
    "deferred_revenue_days": "Deferred revenue (in days of revenue)",
    "asset_turnover": "Asset turnover (revenue per dollar of assets)",
}

METRIC_NAMES = {
    **_OWN_METRIC_NAMES,
    **{f"{figure}_{suffix}": f"{subject} {phrase}"
       for figure, subject in _GROWTH_SUBJECTS.items()
       for suffix, phrase in _GROWTH_PHRASES.items()},
}

_RATIOS = frozenset({"net_debt_to_ebitda", "ebitda_to_interest", "cfo_to_net_income", "asset_turnover"})
_PER_SHARE = frozenset({"eps", "fcf_per_share", "book_value_per_diluted_share"})


def metric_unit(metric: str) -> str:
    if metric.endswith("_pct"):
        return "percent"
    if metric in _PER_SHARE:
        return "USD per share"
    if metric.endswith("_days"):
        return "days"
    if metric in _RATIOS:
        return "ratio"
    return "USD"
