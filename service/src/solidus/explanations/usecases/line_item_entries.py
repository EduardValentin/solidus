from solidus.explanations.ports.facade import Entry

LINE_ITEM_ENTRIES: dict[str, Entry] = {
    "revenue": Entry(
        "The money the company earned from selling its goods and services in the period, before any cost is "
        "taken off.",
        "Every margin and growth figure on the page starts from it.",
        "It counts a sale when it is earned, which can be before or after the cash arrives.",
    ),
    "net_income": Entry(
        "The profit left for the period after every cost, including interest on borrowed money and income tax.",
        "It shows what the business earned for its owners under accounting rules.",
        "One-off gains and charges are inside it, so a single period can mislead.",
    ),
    "gross_profit": Entry(
        "Revenue less the direct cost of making or delivering what was sold.",
        "It shows what each sale leaves to pay for running and growing the business.",
        "Companies differ in which costs they count as direct, so compare companies with care.",
    ),
    "cost_of_revenue": Entry(
        "The direct cost of making or delivering the goods and services sold in the period.",
        "It shows how much of the money from sales is used up in producing them.",
        "Each company decides which costs belong here and which count as running costs.",
    ),
    "operating_income": Entry(
        "The profit from running the business, after direct costs and running costs but before interest and "
        "income tax.",
        "It shows what the business itself earns, whatever way it is financed.",
        "One-off charges, such as the cost of closing sites, can sit inside it.",
    ),
    "cfo": Entry(
        "The cash that day-to-day business brought in during the period, after paying suppliers, staff and taxes.",
        "It shows whether reported profit arrives as money.",
        "Paying suppliers later or collecting from customers sooner lifts it for a while.",
    ),
    "capex": Entry(
        "The cash spent on buildings, equipment and other long-lived things the business uses.",
        "It shows how much the company has to put back to keep running and to grow.",
        "The filing does not separate spending that replaces old things from spending that adds new ones.",
    ),
    "cash": Entry(
        "Money in the bank and investments that turn into money almost at once, on the closing date of the period.",
        "It shows what the company can pay with right away.",
        "It is a snapshot of one day, and part of it may be hard to move between countries.",
    ),
    "long_term_debt": Entry(
        "Borrowed money that falls due more than a year after the closing date of the period.",
        "It shows the obligations that interest and repayments will come from in later years.",
        "Rent promised under leases is usually reported separately and is not counted here.",
    ),
    "current_debt": Entry(
        "Borrowed money that falls due within a year of the closing date of the period.",
        "It shows what has to be repaid or borrowed again soon.",
    ),
    "diluted_shares": Entry(
        "The average number of shares over the period, counting the extra shares that stock options and similar "
        "promises could create.",
        "Each shareholder's slice of the business shrinks when this number rises.",
        "Promises that would raise the profit per share are left out of the count.",
    ),
    "sbc": Entry(
        "The value of the pay that employees received in company shares or in rights to buy them.",
        "It shows a real cost that uses no cash and spreads ownership across more shares.",
        "Cash flow adds it back, so cash figures look larger than they would if staff were paid in money.",
    ),
    "buybacks": Entry(
        "The cash the company spent buying its own shares back from shareholders.",
        "It shows how much money went to shrinking the share count.",
        "Shares issued to employees can offset the purchases, so check whether the share count actually fell.",
    ),
    "dividends_paid": Entry(
        "The cash the company paid out to its shareholders in the period.",
        "It shows how much of the business's money reaches owners directly.",
    ),
    "depreciation_amortization": Entry(
        "The part of the cost of long-lived things, such as equipment or bought software, charged against profit "
        "in this period.",
        "It shows how fast the company's past spending is being used up.",
        "Management estimates how long each thing lasts, and that estimate moves the charge.",
    ),
    "interest_expense": Entry(
        "The cost of borrowing money during the period.",
        "It shows how much profit goes to lenders before owners get any.",
        "Some companies report it only after subtracting the interest they earned.",
    ),
    "pretax_income": Entry(
        "The profit for the period after every cost except income tax.",
        "It shows what the company earned before the tax rules of each country take their share.",
    ),
    "income_tax_expense": Entry(
        "The income tax charged against this period's profit.",
        "It shows how much of the profit goes to governments.",
        "It differs from the tax actually paid in cash, because some of it falls due in other years.",
    ),
    "nonoperating_income": Entry(
        "Gains and losses from outside the main business, such as interest earned or changes in currency values.",
        "It shows how much profit depends on things other than selling to customers.",
        "These amounts often do not repeat.",
    ),
    "sales_marketing": Entry(
        "The cost of finding and winning customers, such as advertising and the pay of sales staff.",
        "Set beside revenue, it shows what the company spends to keep sales coming.",
    ),
    "research_development": Entry(
        "The cost of creating new products and improving existing ones.",
        "It shows how much the company spends on what it hopes to sell later.",
        "Accounting rules charge most of it at once, although its benefit may arrive years later.",
    ),
    "general_admin": Entry(
        "The cost of running the company as a whole, such as management, finance and legal staff.",
        "It shows the overhead that sales have to cover.",
    ),
    "selling_general_admin": Entry(
        "The cost of selling and of running the company, reported as a single amount.",
        "It is usually the main running cost between gross profit and operating profit.",
        "What each company puts inside it differs, so compare companies with care.",
    ),
    "total_assets": Entry(
        "Everything the company owns or controls that has value, as recorded on the closing date of the period.",
        "It shows the size of what the business works with.",
        "Most items are recorded at what they cost, not at what they would sell for.",
    ),
    "total_liabilities": Entry(
        "Everything the company owes to others on the closing date of the period.",
        "It shows how much of what the company has is claimed by others before shareholders.",
        "Some promises, such as future purchases, appear only in the notes to the statements.",
    ),
    "book_equity": Entry(
        "What the company owns less what it owes, as recorded in its accounts.",
        "It shows the accounting value of the shareholders' stake.",
        "Share buybacks can make it very small or negative while the business stays sound.",
    ),
    "short_term_investments": Entry(
        "Money placed in bonds and other securities that the company expects to turn into cash within a year.",
        "It is spare money beyond the cash balance that can be used fairly quickly.",
    ),
    "receivables": Entry(
        "Money customers owe for goods and services already delivered.",
        "A rise faster than revenue can mean customers are paying more slowly.",
        "The amount already assumes that some customers will never pay, which is an estimate.",
    ),
    "accounts_payable": Entry(
        "Money the company owes suppliers for goods and services already received.",
        "It shows how far suppliers are funding the business while they wait to be paid.",
    ),
    "deferred_revenue": Entry(
        "Money customers have paid for goods or services the company has yet to deliver.",
        "It shows business already paid for that will count as revenue later.",
        "The figure may cover only the part due within a year.",
    ),
    "goodwill": Entry(
        "The part of the price paid for other businesses that exceeds the value of what could be identified and "
        "listed, less their debts.",
        "It shows how much the company paid for hopes about businesses it bought.",
        "It stays on the books until management judges it has lost value.",
    ),
    "intangibles": Entry(
        "Valuable things with no physical form, such as patents and customer lists, mostly gained by buying other "
        "businesses.",
        "It shows how much of the recorded assets rests on rights and relationships.",
        "Brands and software the company built itself are mostly missing.",
    ),
    "acquisitions": Entry(
        "The cash paid to buy other businesses, less the cash those businesses held.",
        "It shows how much growth the company is buying rather than building.",
        "Purchases paid for with shares are not included.",
    ),
    "debt_issued": Entry(
        "The cash received from new borrowing during the period.",
        "It shows how much the company relied on lenders for money.",
        "New borrowing often only replaces older debt, so read it beside the repayments.",
    ),
    "debt_repaid": Entry(
        "The cash used to pay back borrowed money during the period.",
        "It shows how much money went to lenders rather than to the business or its owners.",
    ),
    "shares_outstanding": Entry(
        "The number of shares held by investors on a date stated at the front of a filing.",
        "It is the count that turns the price of a share into the price of the whole company.",
        "That date is usually later than the end of the period.",
    ),
    "inventory": Entry(
        "The goods and materials the company holds that it has not yet sold.",
        "A rise faster than sales can point to products that are not selling.",
        "Old goods may be recorded at more than they can be sold for.",
    ),
    "ppe_net": Entry(
        "Land, buildings and equipment at what they cost, less the wear already charged against profit.",
        "It shows how much physical investment the business needs.",
        "Old property can be worth far more or less than this recorded amount.",
    ),
    "operating_lease_assets": Entry(
        "The recorded value of the right to use rented property and equipment for the rest of each lease.",
        "It shows how much of what the business runs on is rented rather than owned.",
        "The matching rent obligation is a promise much like debt, though it is reported separately.",
    ),
    "total_current_assets": Entry(
        "Cash and everything expected to turn into cash or be used up within a year.",
        "Set beside the bills due in the same year, it shows whether the company can pay them.",
    ),
    "total_current_liabilities": Entry(
        "Everything the company has to pay or deliver within a year.",
        "It shows the near-term claims on the company's money.",
    ),
    "total_liabilities_and_equity": Entry(
        "What the company owes plus the shareholders' recorded stake.",
        "It equals total assets, which confirms that the statement of what is owned and owed adds up.",
    ),
    "other_assets": Entry(
        "The assets on the company's statement that no other line here covers.",
        "It keeps the listed assets adding up to the total the company filed.",
        "It gathers unlike things, so a change in it needs the filed statement to be understood.",
    ),
    "other_liabilities": Entry(
        "The amounts owed on the company's statement that no other line here covers.",
        "It keeps the listed obligations adding up to the total the company filed.",
        "It gathers unlike things, so a change in it needs the filed statement to be understood.",
    ),
    "other_equity": Entry(
        "The parts of the shareholders' recorded stake that no other line here covers, such as money paid in and "
        "profits kept.",
        "It completes the shareholders' side of the statement of what is owned and owed.",
        "It gathers unlike things, so a change in it needs the filed statement to be understood.",
    ),
}
