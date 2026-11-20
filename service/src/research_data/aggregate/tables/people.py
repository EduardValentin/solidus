from collections.abc import Sequence

from research_data.aggregate.tables.company import date_text
from research_data.aggregate.tables.model import BuiltTable, Cell, figure_cell
from research_data.domain.records import InsiderTransaction

COLUMNS = ("Person", "Role", "Shares bought on the open market", "Average price paid",
           "Shares sold on the open market", "Average price received")
TITLE = "Insider purchases and sales on the open market (whole shares and US dollars per share)"
NO_TRADES_NOTE = "No open-market purchases or sales were reported."


def _shares(trades: Sequence[InsiderTransaction]) -> float:
    return sum(trade.shares for trade in trades)


def _average_price(trades: Sequence[InsiderTransaction]) -> float | None:
    priced = [trade for trade in trades if trade.price is not None]
    shares = _shares(priced)
    return sum(trade.shares * trade.price for trade in priced) / shares if shares else None


def _person_row(trades: Sequence[InsiderTransaction]) -> tuple[Cell, ...]:
    bought = [trade for trade in trades if trade.direction == "acquired"]
    sold = [trade for trade in trades if trade.direction == "disposed"]
    latest = max(trades, key=lambda trade: trade.date)
    return (Cell(latest.insider), Cell(latest.role),
            figure_cell(_shares(bought), "count"), figure_cell(_average_price(bought), "USD per share"),
            figure_cell(_shares(sold), "count"), figure_cell(_average_price(sold), "USD per share"))


def insider_transactions(transactions: Sequence[InsiderTransaction]) -> BuiltTable:
    counted = [trade for trade in transactions if trade.open_market]
    if not counted:
        return BuiltTable("insider_transactions", TITLE, COLUMNS, (), (NO_TRADES_NOTE,))
    by_person: dict[str, list[InsiderTransaction]] = {}
    for trade in counted:
        by_person.setdefault(trade.insider, []).append(trade)
    people = sorted(by_person.values(), key=lambda trades: (-_shares(trades), trades[0].insider))
    days = [trade.date for trade in counted]
    note = f"Open-market transactions from {date_text(min(days))} to {date_text(max(days))}."
    return BuiltTable("insider_transactions", TITLE, COLUMNS, tuple(_person_row(trades) for trades in people), (note,))
