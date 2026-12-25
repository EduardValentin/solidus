from solidus.explanations.ports.facade import Entry

_OWN_METRIC_ENTRIES: dict[str, Entry] = {
    "gross_margin_pct": Entry(
        "The share of revenue, meaning money from sales, that is left after the direct cost of making or "
        "delivering what was sold.",
        "It shows what each sale leaves to pay for running and growing the business.",
        "The company does not report it; the service computes it, and companies differ in which costs they "
        "count as direct.",
        formulas=("gross_profit / revenue * 100", "(revenue - cost_of_revenue) / revenue * 100"),
    ),
    "operating_margin_pct": Entry(
        "The share of revenue, meaning money from sales, that is left after direct costs and running costs but "
        "before interest and income tax.",
        "It shows how much of each sale the business itself keeps as profit.",
        "The company does not report it; the service computes it, and one-off charges can move it.",
        formulas=("operating_income / revenue * 100",),
    ),
    "net_margin_pct": Entry(
        "The share of revenue, meaning money from sales, that is left as profit after every cost, interest and "
        "income tax.",
        "It shows how much of each sale ends up belonging to the owners.",
        "The company does not report it; the service computes it, and one-off gains and charges are inside it.",
        formulas=("net_income / revenue * 100",),
    ),
    "ebitda": Entry(
        "Operating profit, which is profit before interest and income tax, with the yearly charge for wearing "
        "out long-lived assets added back.",
        "It shows what the business earns before financing, tax and the cost of past investments.",
        "The company does not report it under accounting rules, and it leaves out the spending needed to replace "
        "what wears out.",
        formulas=("operating_income + depreciation_amortization",),
    ),
    "ebitda_margin_pct": Entry(
        "Operating profit before the yearly charges for wearing out long-lived assets, as a share of revenue, "
        "meaning money from sales.",
        "It lets businesses with different past investments be compared on what sales leave.",
        "The company does not report it; the service computes it, and it ignores what replacing assets costs.",
        formulas=("(operating_income + depreciation_amortization) / revenue * 100",),
    ),
    "effective_tax_rate_pct": Entry(
        "The income tax charged for the period as a share of the profit before that tax.",
        "It shows how much of the profit goes to governments under accounting rules.",
        "It can differ widely from the tax paid in cash, and one-off items can move it.",
        formulas=("income_tax_expense / pretax_income * 100",),
    ),
    "nopat": Entry(
        "Profit from running the business, less income tax at the rate the company was charged, as if it had "
        "no debt.",
        "It shows what the operations earn however they are financed.",
        "The company does not report it; the service computes it, and an unusual tax rate distorts it.",
        formulas=("operating_income * (1 - income_tax_expense / pretax_income)",),
    ),
    "total_debt": Entry(
        "All borrowed money the company still has to repay, both within a year of the closing date and later.",
        "It shows the size of the obligations that interest and repayments come from.",
        "The company does not report this total as such; the service adds it up, leaving out rent promised "
        "under leases.",
        formulas=("long_term_debt + current_debt",),
    ),
    "net_debt": Entry(
        "Borrowed money less the cash and short-term investments that could be used to repay it.",
        "It shows what would still be owed after using the money on hand.",
        "The company does not report it under accounting rules; a value below zero means the money on hand "
        "exceeds the borrowing.",
        formulas=("long_term_debt + current_debt - cash - short_term_investments",),
    ),
    "invested_capital": Entry(
        "The money lenders and shareholders have put into the business and left there, less the cash and "
        "short-term investments it holds.",
        "It shows how much money is tied up in running the business.",
        "The company does not report it; the service computes it from accounting values, not market prices.",
        formulas=("long_term_debt + current_debt + book_equity - cash - short_term_investments",),
    ),
    "balance_sheet_gap": Entry(
        "What is left after taking liabilities, meaning what is owed, and shareholders' equity, the owners' "
        "share, away from everything the company owns.",
        "It tests whether the stored balance sheet adds up.",
        "The company does not report it; an amount other than nothing can mean a part of the balance sheet is "
        "missing here.",
        formulas=("total_assets - total_liabilities - book_equity",),
    ),
    "fcf": Entry(
        "The cash the business brought in, less what it spent on buildings, equipment and other long-lived "
        "things.",
        "It shows the cash left to repay debt, pay shareholders or buy other businesses.",
        "The company does not report it under accounting rules, and delaying payments to suppliers lifts it.",
        formulas=("cfo - capex",),
    ),
    "fcf_margin_pct": Entry(
        "Free cash flow, meaning business cash less spending on long-lived things, as a share of revenue, the "
        "money from sales.",
        "It shows how much of each sale turns into cash that is free to use.",
        "The company does not report it; the service computes it, and the timing of payments moves it.",
        formulas=("(cfo - capex) / revenue * 100",),
    ),
    "sbc_pct_of_revenue": Entry(
        "The value of shares and share options given to staff as pay, as a share of revenue, the money from "
        "sales.",
        "It shows how much of the pay bill is met with ownership instead of cash.",
        "The company does not report this share, and the charge rests on an estimate of what the awards are "
        "worth.",
        formulas=("sbc / revenue * 100",),
    ),
    "eps": Entry(
        "The profit for the period divided by the number of shares, counting those that could still be created "
        "from options and other awards.",
        "It shows how much profit stands behind each share.",
        "Buying back shares lifts it even when profit stays the same.",
        formulas=("net_income / diluted_shares",),
    ),
    "fcf_per_share": Entry(
        "Free cash flow, meaning business cash less spending on long-lived things, divided by the shares "
        "including those that awards could create.",
        "It shows how much spare cash stands behind each share.",
        "The company does not report it under accounting rules, and buying back shares lifts it.",
        formulas=("(cfo - capex) / diluted_shares",),
    ),
    "book_value_per_diluted_share": Entry(
        "Shareholders' equity, meaning what the company owns less what it owes, divided by the shares including "
        "those that awards could create.",
        "It shows the accounting value standing behind each share.",
        "The company does not report it in this form, and accounting values can be far from market prices.",
        formulas=("book_equity / diluted_shares",),
    ),
    "net_debt_to_ebitda": Entry(
        "Borrowing left after cash, divided by yearly operating profit before the charges for wearing out "
        "assets.",
        "It shows how many years of that profit it would take to repay the debt.",
        "The company does not report it under accounting rules, and lenders often define it differently.",
        formulas=("(long_term_debt + current_debt - cash - short_term_investments) / "
                  "(operating_income + depreciation_amortization)",),
    ),
    "ebitda_to_interest": Entry(
        "Operating profit before the charges for wearing out assets, divided by the interest charged on "
        "borrowed money.",
        "It shows how many times over the business earns its interest bill.",
        "The company does not report it under accounting rules, and it leaves out repaying the debt itself.",
        formulas=("(operating_income + depreciation_amortization) / interest_expense",),
    ),
    "roic_pct": Entry(
        "Operating profit after tax, as a share of the money lenders and shareholders have put into the business, "
        "less the cash it holds.",
        "It shows how much profit each dollar tied up in the business produces.",
        "The company does not report it; a large cash balance or share buybacks can move it while the business "
        "stays the same.",
        formulas=("operating_income * (1 - income_tax_expense / pretax_income) / "
                  "(long_term_debt + current_debt + book_equity - cash - short_term_investments) * 100",),
    ),
    "roe_pct": Entry(
        "Profit after every cost, as a share of shareholders' equity, meaning what the company owns less what "
        "it owes.",
        "It shows what the business earns on the owners' share as the accounts record it.",
        "The company does not report it; borrowing more or buying back shares can lift it.",
        formulas=("net_income / book_equity * 100",),
    ),
    "fcf_conversion_pct": Entry(
        "Free cash flow, meaning business cash less spending on long-lived things, as a share of accounting "
        "profit after all costs.",
        "It shows how much of the reported profit arrives as spare cash.",
        "The company does not report it, and it can swing widely when profit is small.",
        formulas=("(cfo - capex) / net_income * 100",),
    ),
    "cfo_to_net_income": Entry(
        "The cash that day-to-day business brought in, divided by the accounting profit after all costs.",
        "It shows whether profit is backed by money coming in.",
        "The company does not report it, and collecting early or paying late lifts it for a while.",
        formulas=("cfo / net_income",),
    ),
    "dso_days": Entry(
        "Money customers still owe at the closing date, expressed as the number of days of sales it represents.",
        "It shows how long the company waits to be paid.",
        "The company does not report it; the service uses the closing balance, which one busy season can "
        "distort.",
        formulas=("receivables / revenue * 365",),
    ),
    "dpo_days": Entry(
        "Money the company still owes suppliers at the closing date, expressed as days of the direct cost of "
        "what it sold.",
        "It shows how long the company takes to pay.",
        "The company does not report it; the service uses the closing balance, which payment timing can distort.",
        formulas=("accounts_payable / cost_of_revenue * 365",),
    ),
    "deferred_revenue_days": Entry(
        "Money customers paid ahead for things not yet delivered, expressed as the number of days of revenue, "
        "meaning sales.",
        "It shows how far customers pay before they are served.",
        "The company does not report it in days, and the closing balance can swing with the season.",
        formulas=("deferred_revenue / revenue * 365",),
    ),
    "asset_turnover": Entry(
        "Revenue, meaning money from sales, divided by everything the company owns at the closing date.",
        "It shows how much selling the business gets out of what it holds.",
        "The company does not report it, and old assets carried at low values make it look higher.",
        formulas=("revenue / total_assets",),
    ),
}

_GROWTH_SUBJECTS = {
    "revenue": "revenue, the money from sales",
    "operating_income": "operating profit, the profit before interest and tax",
    "net_income": "net profit, the profit after all costs",
    "eps": "profit per share",
    "fcf": "free cash flow, the cash left after investment",
}

_GROWTH_ENTRIES = {
    "growth_pct": Entry(
        "The change in {subject}, from the same period a year before, as a share of the earlier amount.",
        "It shows how fast this figure is moving.",
        "The company does not report this rate as computed here, and an unusual earlier period distorts it.",
    ),
    "growth_3y_pct": Entry(
        "The steady yearly rate that would take {subject}, from its level three years earlier to its level now.",
        "It shows the pace over several years with single years smoothed out.",
        "The company does not report it, and only the two end years count.",
    ),
    "growth_5y_pct": Entry(
        "The steady yearly rate that would take {subject}, from its level five years earlier to its level now.",
        "It shows the pace over a longer stretch with single years smoothed out.",
        "The company does not report it, and only the two end years count.",
    ),
    "growth_window_pct": Entry(
        "The steady yearly rate that would take {subject}, from the earliest stored year to the latest.",
        "It shows the pace over the whole history the service holds.",
        "The company does not report it, and an unusual first or last year moves it.",
    ),
}


def _growth_entry(figure: str, subject: str, kind: str, template: Entry) -> Entry:
    formulas = (f"({figure} - prior({figure})) / prior({figure}) * 100",) if kind == "growth_pct" else ()
    return Entry(template.what.format(subject=subject), template.why_it_matters, template.watch_out, formulas)


METRIC_ENTRIES: dict[str, Entry] = {
    **_OWN_METRIC_ENTRIES,
    **{
        f"{figure}_{kind}": _growth_entry(figure, subject, kind, template)
        for figure, subject in _GROWTH_SUBJECTS.items()
        for kind, template in _GROWTH_ENTRIES.items()
    },
}
