from dataclasses import dataclass

COVER_STATEMENT = "cover"
DECLARABLE_STATEMENTS = ("income", "cash_flow")


@dataclass(frozen=True)
class NoteRule:
    label: str
    excluded: tuple[str, ...] = ()
    specific_labels: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class LineItem:
    name: str
    statement: str
    unit: str
    defaults: tuple[str, ...]
    label_patterns: tuple[str, ...] = ()
    balance_side: str | None = None
    notes_allowed: bool = False
    # A row matched by its label is a sub-total when a larger row's label matches this
    totalled_by: str | None = None
    filed_alternatives: tuple[tuple[str, str], ...] = ()
    competing_label: str | None = None
    required_parent: str | None = None
    example_label: str | None = None
    note: NoteRule | None = None
    qualified_label: str | None = None
    additive_parts: tuple[tuple[str, str], ...] = ()

    @property
    def needs_filed_context(self) -> bool:
        return bool(self.filed_alternatives or self.required_parent or self.competing_label)


@dataclass(frozen=True)
class Identity:
    name: str
    total: str
    parts: tuple[tuple[int, str], ...]


def _gaap(*names: str) -> tuple[str, ...]:
    return tuple(f"us-gaap:{name}" for name in names)


_LONG_TERM_DEBT = _gaap(
    "LongTermDebtNoncurrent",
    "LongTermDebtAndFinanceLeaseObligationsNoncurrent",
    "ConvertibleDebtNoncurrent",
    "DebtInstrumentFaceAmount",
    # Last: some filers tag the fair-value column of the debt note with it, and a
    # series mixing fair value and carrying value is not a debt series.
    "LongTermDebt",
)

_RECEIVABLES = _gaap(
    "AccountsReceivableNetCurrent",
    "ReceivablesNetCurrent",
    # Held-for-sale balances need an explicit trade receivables label in a note.
    "TradeReceivablesHeldForSaleAmount",
)

_INVESTING = "us-gaap:NetCashProvidedByUsedInInvestingActivities"
_FINANCING = "us-gaap:NetCashProvidedByUsedInFinancingActivities"

_ITEMS = (
    LineItem("revenue", "income", "USD", _gaap(
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueNet",
        "Revenue",
    ), label_patterns=(r"^(total )?(net )?(operating )?(revenues?|sales)$",),
        totalled_by=r"^(?!cost)(?!.*\b(expenses?|marketing|administrative)\b).*\b(revenues?|sales)\b"),
    LineItem("net_income", "income", "USD", _gaap(
        "NetIncomeLoss",
        "ProfitLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
    )),
    LineItem("gross_profit", "income", "USD", _gaap("GrossProfit"),
        example_label=r"(?:total )?gross profit"),
    LineItem("cost_of_revenue", "income", "USD", _gaap(
        "CostOfRevenue",
        "CostOfGoodsAndServicesSold",
        "CostOfServices",
        "CostOfGoodsSold",
    )),
    LineItem(
        "operating_income",
        "income",
        "USD",
        _gaap("OperatingIncomeLoss"),
        label_patterns=(
            r"^(total )?operating (income|loss|income \(loss\))$",
            r"^(income|loss|income \(loss\)) from operations$",
        ),
        example_label=r"(?:operating profit|profit from operations)"),
    LineItem("cfo", "cash_flow", "USD", _gaap(
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    )),
    LineItem("capex", "cash_flow", "USD", _gaap(
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "PaymentsForPropertyPlantAndEquipment",
    ),
        required_parent=_INVESTING,
        example_label=r"(?:purchases? of|payments? for) property,? plant and equipment"),
    LineItem("cash", "balance", "USD", _gaap(
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "Cash",
    ), balance_side="asset"),
    LineItem("long_term_debt", "balance", "USD", _LONG_TERM_DEBT, balance_side="liability",
        filed_alternatives=(("us-gaap:LongTermDebtAndCapitalLeaseObligations", r"long[ -]term debt"),),
        required_parent="us-gaap:LiabilitiesAndStockholdersEquity",
        competing_label=r"^(?:long[ -]term debt|senior notes|convertible debt)",
        example_label=r"long[ -]term debt,? (?:net of current portion|noncurrent)"),
    LineItem("current_debt", "balance", "USD", _gaap(
        "LongTermDebtCurrent",
        "LongTermDebtAndFinanceLeaseObligationsCurrent",
        "ConvertibleDebtCurrent",
        "DebtCurrent",
        "ShortTermBorrowings",
        "NotesPayableCurrent",
    ), balance_side="liability",
        filed_alternatives=(("us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent",
                             r"current (?:maturities|portion) of long[ -]term debt"),),
        additive_parts=(
            ("us-gaap:NotesAndLoansPayable", r"loans and notes payable"),
            ("us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent", r"current maturities of long[ -]term debt"),
        ),
        required_parent="us-gaap:LiabilitiesCurrent",
        competing_label=r"debt|borrowings?|loans?|notes payable|commercial paper|credit facilit",
        example_label=r"(?:short[ -]term debt|current portion of long[ -]term debt)"),
    LineItem("diluted_shares", "income", "shares", _gaap(
        "WeightedAverageNumberOfDilutedSharesOutstanding",
    ), notes_allowed=True),
    LineItem("sbc", "cash_flow", "USD", _gaap(
        "ShareBasedCompensation",
        "AllocatedShareBasedCompensationExpense",
    ), notes_allowed=True,
        example_label=r"(?:stock|share)[ -]based compensation(?: expense)?"),
    LineItem("buybacks", "cash_flow", "USD", _gaap(
        "PaymentsForRepurchaseOfCommonStock",
        "PaymentsForRepurchaseOfEquity",
    ),
        required_parent=_FINANCING,
        example_label=r"(?:repurchases? of common stock|common stock repurchases?)"),
    LineItem("dividends_paid", "cash_flow", "USD", _gaap(
        "PaymentsOfDividends",
        "PaymentsOfDividendsCommonStock",
    ),
        filed_alternatives=(("us-gaap:PaymentsOfDividendsPreferredStockAndPreferenceStock",
                             r"cash dividends paid on preferred stock"),),
        competing_label=r"dividend|distribution to (?:stock|share)holders",
        required_parent=_FINANCING,
        example_label=r"(?:cash dividends paid|payments? of dividends|dividends paid)"),
    LineItem("depreciation_amortization", "cash_flow", "USD", _gaap(
        "DepreciationDepletionAndAmortization",
        "DepreciationAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
        "Depreciation",
    ), notes_allowed=True),
    LineItem("interest_expense", "income", "USD", _gaap(
        "InterestExpense",
        "InterestExpenseNonoperating",
        "InterestExpenseDebt",
    ), notes_allowed=True,
        example_label=r"interest expense"),
    LineItem("pretax_income", "income", "USD", _gaap(
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    )),
    LineItem("income_tax_expense", "income", "USD", _gaap("IncomeTaxExpenseBenefit")),
    LineItem("nonoperating_income", "income", "USD", _gaap(
        "NonoperatingIncomeExpense",
        "OtherNonoperatingIncomeExpense",
    )),
    LineItem("sales_marketing", "income", "USD", _gaap("SellingAndMarketingExpense"), notes_allowed=True,
        filed_alternatives=(("us-gaap:MarketingExpense", r"marketing( expenses?)?"),),
        competing_label=r"selling|sales (?:and|&) marketing",
        example_label=r"(?:selling|sales) and marketing(?: expenses?)?"),
    LineItem("research_development", "income", "USD", _gaap("ResearchAndDevelopmentExpense"), notes_allowed=True,
        filed_alternatives=(("us-gaap:ResearchAndDevelopmentExpenseSoftwareExcludingAcquiredInProcessCost",
                             r"research and development"),),
        competing_label=r"research|development expense",
        required_parent="us-gaap:OperatingExpenses",
        example_label=r"research and development(?: expenses?)?"),
    LineItem("general_admin", "income", "USD", _gaap("GeneralAndAdministrativeExpense"), notes_allowed=True,
        example_label=r"general and administrative(?: expenses?)?"),
    LineItem("selling_general_admin", "income", "USD", _gaap("SellingGeneralAndAdministrativeExpense"),
        example_label=r"(?:selling|sales|marketing),? general and administrative(?: expenses?)?"),
    LineItem("total_assets", "balance", "USD", _gaap("Assets")),
    LineItem("total_liabilities", "balance", "USD", _gaap("Liabilities"),
        example_label=r"total liabilities"),
    LineItem("book_equity", "balance", "USD", _gaap(
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ), balance_side="equity"),
    LineItem("short_term_investments", "balance", "USD", _gaap(
        "ShortTermInvestments",
        "MarketableSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent",
        "AvailableForSaleSecuritiesCurrent",
    ), balance_side="asset",
        label_patterns=(r"marketable securities",),
        competing_label=r"investments?|marketable securities|treasury bills",
        required_parent="us-gaap:AssetsCurrent",
        example_label=r"(?:short[ -]term investments|marketable securities|treasury bills)(?:, current)?"),
    LineItem("receivables", "balance", "USD", _RECEIVABLES, balance_side="asset",
        note=NoteRule(r"(?:trade|accounts) receivables?(?:,? net)?",
                      specific_labels=(("us-gaap:TradeReceivablesHeldForSaleAmount", "trade receivables"),)),
        example_label=r"(?:trade|accounts) receivables?,? net"),
    LineItem("accounts_payable", "balance", "USD", _gaap("AccountsPayableCurrent", "AccountsPayableTradeCurrent"),
        balance_side="liability",
        note=NoteRule(r"accounts payable"), example_label=r"accounts payable"),
    LineItem("deferred_revenue", "balance", "USD", _gaap(
        "ContractWithCustomerLiabilityCurrent",
        "DeferredRevenueCurrent",
    ), balance_side="liability",
        note=NoteRule(r"(?:deferred revenue|contract liabilities|unearned revenue)(?:,? current)?",
                      excluded=_gaap("ContractWithCustomerLiabilityNoncurrent", "ContractWithCustomerLiability",
                                     "DeferredRevenueNoncurrent")),
        example_label=r"(?:deferred revenue|contract liabilities),? current"),
    LineItem("goodwill", "balance", "USD", _gaap("Goodwill"), balance_side="asset", note=NoteRule(r"goodwill")),
    LineItem("intangibles", "balance", "USD", _gaap("IntangibleAssetsNetExcludingGoodwill"), balance_side="asset",
        filed_alternatives=(
            ("us-gaap:OtherIntangibleAssetsNet", r"other intangibles,? net"),
            ("us-gaap:FiniteLivedIntangibleAssetsNet", r"intangible assets,? net"),
        ),
        competing_label=r"intangibl|trademarks?|patents?",
        required_parent="us-gaap:Assets",
        example_label=r"intangible assets,? net"),
    LineItem("acquisitions", "cash_flow", "USD", _gaap("PaymentsToAcquireBusinessesNetOfCashAcquired"),
        label_patterns=(r"(?:business )?acquisitions?,? net of cash acquired",),
        qualified_label=r"(?:business )?acquisitions?,? net of cash acquired,? all others",
        competing_label=(r"^(?!(?:reissuance of treasury stock|issuance of common stock|noncash|gain resulting from) )"
                         r".*(?:acquisition|purchase of (a )?business)"),
        required_parent=_INVESTING),
    LineItem("debt_issued", "cash_flow", "USD", _gaap(
        "ProceedsFromIssuanceOfLongTermDebt",
        "ProceedsFromIssuanceOfDebt",
    ), filed_alternatives=((
        "us-gaap:ProceedsFromShortTermDebt",
        r"proceeds from (?:issuance of )?debt(?: and commercial paper issuance)?(?:, net of issuance costs)?",
    ),),
        competing_label=r"proceeds from .*?(?:debt|borrow|loan|notes)",
        required_parent=_FINANCING,
        example_label=r"proceeds from (?:issuance of )?(?:long[ -]term )?debt(?:, net of issuance costs)?"),
    LineItem("debt_repaid", "cash_flow", "USD", _gaap(
        "RepaymentsOfLongTermDebt",
        "RepaymentsOfDebt",
    ),
        filed_alternatives=(
            ("us-gaap:RepaymentsOfLinesOfCredit", r"(?:payments? on|repayments? of) (?:a )?term loan"),
            ("us-gaap:RepaymentsOfDebtAndCapitalLeaseObligations",
             r"payments of loans, notes payable and long[ -]term debt"),
        ),
        competing_label=r"(?:repayments?|payments?|redemptions?) (?:on|of) (?!.*(?:costs|fees)).*(?:debt|loan|credit|notes)",
        required_parent=_FINANCING,
        example_label=r"(?:payments? on|repayments? of) (?:long[ -]term )?debt"),
    LineItem("shares_outstanding", "cover", "shares", ("dei:EntityCommonStockSharesOutstanding",)),
    LineItem("inventory", "balance", "USD", _gaap("InventoryNet"), balance_side="asset",
        filed_alternatives=(("us-gaap:InventoryFinishedGoodsNetOfReserves", r"inventor(?:y|ies)"),),
        competing_label=r"inventor|raw materials|work in process|finished goods",
        required_parent="us-gaap:AssetsCurrent",
        example_label=r"inventor(?:y|ies)(?:,? net)?"),
    LineItem("ppe_net", "balance", "USD", _gaap("PropertyPlantAndEquipmentNet"), balance_side="asset",
        filed_alternatives=((
            "us-gaap:PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
            r"property,? (?:plant and |and )equipment,? net",
        ),),
        required_parent="us-gaap:Assets",
        competing_label=r"property,? (?:plant and |and )equipment",
        example_label=r"property,? (?:plant and |and )equipment,? net"),
    LineItem("operating_lease_assets", "balance", "USD", _gaap("OperatingLeaseRightOfUseAsset"), balance_side="asset",
        note=NoteRule(r"operating leases?,? right[ -]of[ -]use assets?(?:,? net)?"),
        example_label=r"operating lease right[ -]of[ -]use assets?(?:,? net)?"),
    LineItem("total_current_assets", "balance", "USD", _gaap("AssetsCurrent")),
    LineItem("total_current_liabilities", "balance", "USD", _gaap("LiabilitiesCurrent")),
    LineItem("total_liabilities_and_equity", "balance", "USD", _gaap("LiabilitiesAndStockholdersEquity")),
    LineItem("other_assets", "balance", "USD", (), balance_side="asset"),
    LineItem("other_liabilities", "balance", "USD", (), balance_side="liability"),
    LineItem("other_equity", "balance", "USD", (), balance_side="equity"),
)

REGISTRY: dict[str, LineItem] = {item.name: item for item in _ITEMS}

UNRESOLVED_PROBLEMS = {"unmapped": "no source found", "mismatch": "differs from the filed statement"}

IDENTITIES: tuple[Identity, ...] = (
    Identity("income_bridge", "pretax_income", ((1, "operating_income"), (1, "nonoperating_income"))),
    Identity("gross_profit_bridge", "gross_profit", ((1, "revenue"), (-1, "cost_of_revenue"))),
    Identity("balance_sheet_foots", "total_assets", ((1, "total_liabilities_and_equity"),)),
)
