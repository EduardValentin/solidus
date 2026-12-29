from bisect import bisect_right
from datetime import date

from solidus.collection.ports.facade import StoreReader
from solidus.figures.facade import split_refusal


def _step(label: str, end: float, start: float | None = None) -> dict:
    base = start if start is not None else 0
    return dict(label=label, start=base, end=end, amount=end - base, subtotal=start is None)


def conversion(reader: StoreReader, company: str, frequency: str, period: dict) -> list[dict]:
    amounts = {v.line_item: v.value for v in reader.line_item_values(company, period["fiscal_year"])
               if v.period_type == frequency and v.fiscal_quarter == period["fiscal_quarter"]
               and v.period_end.isoformat() == period["period_end"]}
    sales, gross, operating, net = (amounts.get(key) for key in
                                    ("revenue", "gross_profit", "operating_income", "net_income"))
    if None in (sales, gross, operating, net):
        return []
    steps = [_step("Revenue", sales), _step("Cost of sales", gross, sales), _step("Gross profit", gross),
             _step("Operating expenses", operating, gross), _step("Operating income", operating)]
    pretax = amounts.get("pretax_income")
    if pretax is None:
        steps.append(_step("Tax & other", net, operating))
    else:
        steps.extend([_step("Non-operating", pretax, operating), _step("Tax & other", net, pretax)])
    return [*steps, _step("Net income", net)]


def valuations(reader: StoreReader, company: str, periods: list[dict]) -> list[dict]:
    history = reader.price_history(company) or {}
    days = history.get("days", [])
    if not days:
        return []
    splits = reader.splits(company)
    filings = reader.filings(company) if splits else []
    counts = {(v.fiscal_year, v.period_end.isoformat()): v.value for v in reader.annual_shares(company)
              if v.value and v.value > 0 and not split_refusal(company, v, splits, filings)}
    annual = {(v.fiscal_year, v.line_item): v.value for v in reader.line_item_values(company)
              if v.period_type == "FY"}
    debts = {m.fiscal_year: m.value for m in reader.metrics(company)
             if m.period_type == "FY" and m.metric == "total_debt"}
    result = []
    for period in periods:
        year, end = period["fiscal_year"], period["period_end"]
        shares = counts.get((year, end))
        if not end or not shares:
            continue
        index = bisect_right(days, end) - 1
        if index < 0 or (date.fromisoformat(end) - date.fromisoformat(days[index])).days > 7:
            continue
        cap = shares * history["close"][index]
        sales, net, cash = (annual.get((year, key)) for key in ("revenue", "net_income", "cash"))
        debt = debts.get(year)
        capital = []
        if cash is not None and debt is not None:
            capital = [_step("Market cap", cap), _step("Debt", cap + debt, cap),
                       _step("Cash & equivalents", cap + debt - cash, cap + debt),
                       _step("Enterprise value", cap + debt - cash)]
        result.append(dict(year=year, close_date=days[index], market_cap=cap, revenue=sales, net_income=net,
                           pe=cap / net if net and net > 0 else None,
                           ps=cap / sales if sales and sales > 0 else None, capital=capital))
    return result
