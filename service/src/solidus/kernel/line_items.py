from dataclasses import dataclass

COVER_STATEMENT = "cover"
DECLARABLE_STATEMENTS = ("income", "cash_flow")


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
    # Last: Netflix tags trade receivables here, but receivables held for sale must
    # not be read as trade receivables when a better tag exists.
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
    LineItem("long_term_debt", "balance", "USD", _LONG_TERM_DEBT, balance_side="liability"),
    LineItem("current_debt", "balance", "USD", _gaap(
        "LongTermDebtCurrent",
        "LongTermDebtAndFinanceLeaseObligationsCurrent",
        "ConvertibleDebtCurrent",
        "DebtCurrent",
        "ShortTermBorrowings",
        "NotesPayableCurrent",
    ), balance_side="liability"),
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
        required_parent="us-gaap:AssetsCurrent",
        example_label=r"(?:short[ -]term investments|marketable securities|treasury bills)(?:, current)?"),
    LineItem("receivables", "balance", "USD", _RECEIVABLES, balance_side="asset"),
    LineItem("accounts_payable", "balance", "USD", _gaap("AccountsPayableCurrent"), balance_side="liability"),
    LineItem("deferred_revenue", "balance", "USD", _gaap(
        "ContractWithCustomerLiabilityCurrent",
        "DeferredRevenueCurrent",
    ), balance_side="liability"),
    LineItem("goodwill", "balance", "USD", _gaap("Goodwill"), balance_side="asset"),
    LineItem("intangibles", "balance", "USD", _gaap("IntangibleAssetsNetExcludingGoodwill"), balance_side="asset"),
    LineItem("acquisitions", "cash_flow", "USD", _gaap("PaymentsToAcquireBusinessesNetOfCashAcquired"),
        label_patterns=(r"(?:business )?acquisitions?,? net of cash acquired",),
        competing_label=r"acquisition|purchase of (a )?business",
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
        required_parent=_FINANCING,
        example_label=r"(?:payments? on|repayments? of) (?:long[ -]term )?debt"),
    LineItem("shares_outstanding", "cover", "shares", ("dei:EntityCommonStockSharesOutstanding",)),
    LineItem("inventory", "balance", "USD", _gaap("InventoryNet"), balance_side="asset"),
    LineItem("ppe_net", "balance", "USD", _gaap("PropertyPlantAndEquipmentNet"), balance_side="asset"),
    LineItem("operating_lease_assets", "balance", "USD", _gaap("OperatingLeaseRightOfUseAsset"), balance_side="asset"),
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
