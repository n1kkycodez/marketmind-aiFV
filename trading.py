"""
trading.py
Paper trading rules. Prices come from data.py, storage from database.py.
Every dollar is virtual.
"""

from __future__ import annotations
import math

import database as db
from data import get_ticker_info, resolve_current_price
from utils import clean_ticker


def place_trade(user_id: int, action: str, ticker: str, shares: float) -> tuple[bool, str]:
    """Returns (success, message to show)."""
    symbol = clean_ticker(ticker)
    if symbol is None:
        return False, "Enter a ticker, such as AAPL."
    shares = round(shares, 4) if math.isfinite(shares) else 0
    if shares <= 0:
        return False, "Enter a positive number of shares."

    info = get_ticker_info(symbol)
    price = resolve_current_price(info) if info else None
    if price is None:
        return False, f"Couldn't get a price for {symbol}. Check the symbol, or try again in a minute."

    try:
        realized = db.execute_trade(user_id, symbol, action, shares, price)
    except db.TradeError as error:
        return False, str(error)

    if action == "BUY":
        return True, f"Bought {shares:g} shares of {symbol} at {price:,.2f}."
    word = "gain" if realized >= 0 else "loss"
    return True, f"Sold {shares:g} shares of {symbol} at {price:,.2f}, a realized {word} of {abs(realized):,.2f}."


def get_portfolio_snapshot(user_id: int) -> dict:
    """Cash, holdings at the latest price, and total account value."""
    user = db.get_user_by_id(user_id)
    rows = []
    for h in db.get_holdings(user_id):
        info = get_ticker_info(h["ticker"]) or {}
        price = resolve_current_price(info)
        # Without a price, value the position at cost. Leaving it out would
        # make the account look like it lost the money.
        value_at = price if price is not None else h["avg_price"]
        rows.append({
            "ticker": h["ticker"],
            "name": info.get("shortName") or h["ticker"],
            "sector": info.get("sector") or "Other",
            "shares": h["shares"],
            "avg_price": h["avg_price"],
            "price": price,
            "market_value": h["shares"] * value_at,
            "unrealized_pl": (value_at - h["avg_price"]) * h["shares"],
            "beta": info.get("beta"),
        })
    holdings_value = sum(r["market_value"] for r in rows)
    return {
        "cash_balance": user["cash_balance"],
        "holdings_value": holdings_value,
        "total_value": user["cash_balance"] + holdings_value,
        "rows": rows,
    }
