from datetime import date

from research_data.aggregate.tables.people import insider_transactions
from research_data.domain.records import InsiderTransaction


def trade(insider, day, direction, shares, price, open_market=True, role="Director"):
    code = {"acquired": "P", "disposed": "S"}[direction] if open_market else "M"
    return InsiderTransaction(insider, role, day, code, direction, shares, price, open_market)


def texts(table):
    return [[cell.text for cell in row] for row in table.rows]


def test_only_open_market_trades_are_counted_and_prices_are_weighted_by_shares():
    table = insider_transactions([
        trade("Jane Doe", date(2026, 3, 2), "disposed", 1_000, 100.0, role="Chief Executive Officer"),
        trade("Jane Doe", date(2026, 4, 9), "disposed", 3_000, 80.0, role="Chief Executive Officer"),
        trade("Jane Doe", date(2026, 1, 5), "acquired", 50_000, 0.0, open_market=False),
        trade("John Roe", date(2026, 2, 1), "acquired", 500, 90.5),
        trade("Ann Poe", date(2025, 12, 1), "acquired", 50_000, 0.0, open_market=False),
    ])

    assert table.columns == ("Person", "Role", "Shares bought on the open market", "Average price paid",
                             "Shares sold on the open market", "Average price received")
    assert table.title == ("Insider purchases and sales on the open market "
                           "(whole shares and US dollars per share)")
    assert texts(table) == [
        ["Jane Doe", "Chief Executive Officer", "0", "—", "4,000", "85.00"],
        ["John Roe", "Director", "500", "90.50", "0", "—"],
    ]
    assert table.notes == ("Open-market transactions from 1 Feb 2026 to 9 Apr 2026.",)


def test_no_trades_gives_an_empty_table_with_a_note():
    table = insider_transactions([trade("Ann Poe", date(2025, 12, 1), "acquired", 50_000, 0.0, open_market=False)])

    assert table.rows == ()
    assert table.notes == ("No open-market purchases or sales were reported.",)
