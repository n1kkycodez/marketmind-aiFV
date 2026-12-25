"""
data.py
All external data access lives here: yfinance quotes/history, news feeds,
sentiment scoring. Every public function is cached via st.cache_data so the
UI layer never has to think about rate limits or latency.

Nothing in this file should render UI — return plain dicts / DataFrames.
"""

from __future__ import annotations
from typing import Optional
from urllib.parse import quote_plus
import pandas as pd
import streamlit as st
import yfinance as yf
import feedparser
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from utils import clean_ticker, sentiment_label

_analyzer = SentimentIntensityAnalyzer()

PERIOD_MAP = {
    "1D": ("1d", "5m"),
    "1M": ("1mo", "1d"),
    "6M": ("6mo", "1d"),
    "1Y": ("1y", "1d"),
    "5Y": ("5y", "1wk"),
}


@st.cache_data(ttl=300, show_spinner=False)
def _fetch_ticker_info(ticker: str) -> dict:
    """Raises when Yahoo has no price. st.cache_data doesn't store exceptions,
    so one rate-limited request can't hide a valid ticker for five minutes."""
    stock = yf.Ticker(ticker)
    info = dict(stock.info or {})
    if resolve_current_price(info) is None:
        fast = stock.fast_info  # some tickers only have a price here
        price = fast.get("lastPrice")
        if price is None:
            raise LookupError(f"No price for {ticker}")
        info["currentPrice"] = price
        info.setdefault("previousClose", fast.get("previousClose"))
    return info


def get_ticker_info(ticker: str) -> Optional[dict]:
    """Company profile and snapshot metrics, or None if Yahoo has nothing."""
    symbol = clean_ticker(ticker)
    if symbol is None:
        return None
    try:
        return _fetch_ticker_info(symbol)
    except Exception:
        return None


@st.cache_data(ttl=300, show_spinner=False)
def get_price_history(ticker: str, range_label: str = "1Y") -> pd.DataFrame:
    """Returns OHLCV history for the requested range label (see PERIOD_MAP)."""
    period, interval = PERIOD_MAP.get(range_label, ("1y", "1d"))
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period=period, interval=interval)
        if hist is None or hist.empty:
            return pd.DataFrame()
        hist = hist.reset_index()
        # yfinance names the index column differently for intraday vs daily
        date_col = "Datetime" if "Datetime" in hist.columns else "Date"
        hist = hist.rename(columns={date_col: "Date"})
        return hist
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def get_news(ticker: str, company_name: str = "", limit: int = 8) -> list[dict]:
    """
    Pulls headlines from Yahoo Finance's per-ticker RSS feed and scores
    sentiment with VADER. Falls back to a Google News query if the Yahoo
    feed is empty (e.g. thinly covered tickers).
    """
    feeds_to_try = [
        f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US",
    ]
    if company_name:
        query = quote_plus(f"{company_name} stock")
        feeds_to_try.append(
            f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
        )

    items = []
    for url in feeds_to_try:
        try:
            parsed = feedparser.parse(url)
        except Exception:
            continue
        for entry in parsed.entries[:limit]:
            title = entry.get("title", "")
            if not title:
                continue
            score = _analyzer.polarity_scores(title)
            items.append({
                "headline": title,
                "source": entry.get("source", {}).get("title", "") if isinstance(entry.get("source"), dict) else parsed.feed.get("title", "News"),
                "date": entry.get("published", ""),
                "link": entry.get("link", ""),
                "sentiment": sentiment_label(score["compound"]),
                "sentiment_score": score["compound"],
            })
        if items:
            break

    return items[:limit]


@st.cache_data(ttl=300, show_spinner=False)
def get_competitors_info(tickers: list[str]) -> list[dict]:
    """Lightweight snapshot for a list of competitor tickers, for comparison tables."""
    results = []
    for tk in tickers:
        info = get_ticker_info(tk)
        if info:
            results.append({"ticker": tk, "info": info})
    return results


def resolve_current_price(info: dict) -> Optional[float]:
    return info.get("currentPrice") or info.get("regularMarketPrice")


def resolve_price_change_pct(info: dict) -> Optional[float]:
    price = resolve_current_price(info)
    prev_close = info.get("regularMarketPreviousClose") or info.get("previousClose")
    if price is None or prev_close in (None, 0):
        return None
    return (price - prev_close) / prev_close


# ----------------------------------------------------------------------
# Market dashboard: indices, sector performance, movers
# ----------------------------------------------------------------------

# Yahoo's index tickers (^ prefix). Display name -> ticker symbol.
MARKET_INDICES = {
    "S&P 500": "^GSPC",
    "NASDAQ": "^IXIC",
    "Dow Jones": "^DJI",
    "Russell 2000": "^RUT",
}

# SPDR sector ETFs used as a standard proxy for sector-level performance —
# this is the same approach most retail research sites use, since there's
# no free "sector index" endpoint in yfinance.
SECTOR_ETF_PROXIES = {
    "Technology": "XLK",
    "Healthcare": "XLV",
    "Financials": "XLF",
    "Energy": "XLE",
    "Industrials": "XLI",
    "Utilities": "XLU",
    "Consumer Discretionary": "XLY",
    "Consumer Staples": "XLP",
    "Communication Services": "XLC",
    "Materials": "XLB",
    "Real Estate": "XLRE",
}

COMPANY_NAMES = {
    "AAPL": "Apple", "ABBV": "AbbVie", "ABNB": "Airbnb", "ADBE": "Adobe", "AMD": "AMD",
    "AMZN": "Amazon", "ARKK": "ARK Innovation ETF", "ASML": "ASML", "AVGO": "Broadcom",
    "BA": "Boeing", "BAC": "Bank of America", "BRK-B": "Berkshire Hathaway", "CAT": "Caterpillar",
    "COIN": "Coinbase", "COST": "Costco", "CRM": "Salesforce", "CRWD": "CrowdStrike",
    "CVX": "Chevron", "DDOG": "Datadog", "DIA": "Dow Jones ETF", "DIS": "Disney", "F": "Ford",
    "GE": "GE Aerospace", "GLD": "Gold ETF", "GM": "General Motors", "GOOGL": "Alphabet",
    "HD": "Home Depot", "IBM": "IBM", "INTC": "Intel", "IWM": "Russell 2000 ETF",
    "JNJ": "Johnson & Johnson", "JPM": "JPMorgan Chase", "KO": "Coca-Cola", "LIN": "Linde",
    "LLY": "Eli Lilly", "LRCX": "Lam Research", "MA": "Mastercard", "MCD": "McDonald's",
    "META": "Meta", "MMM": "3M", "MSFT": "Microsoft", "MU": "Micron", "NET": "Cloudflare",
    "NFLX": "Netflix", "NKE": "Nike", "NVDA": "NVIDIA", "ORCL": "Oracle", "PEP": "PepsiCo",
    "PFE": "Pfizer", "PG": "Procter & Gamble", "PLTR": "Palantir", "PYPL": "PayPal",
    "QCOM": "Qualcomm", "QQQ": "Nasdaq-100 ETF", "RIVN": "Rivian", "SCHD": "Schwab Dividend ETF",
    "SHOP": "Shopify", "SNOW": "Snowflake", "SOFI": "SoFi", "SPY": "S&P 500 ETF", "T": "AT&T",
    "TMO": "Thermo Fisher", "TSLA": "Tesla", "TSM": "TSMC", "TXN": "Texas Instruments",
    "UBER": "Uber", "UNH": "UnitedHealth", "V": "Visa", "VOO": "Vanguard S&P 500 ETF",
    "VTI": "Vanguard Total Market ETF", "VZ": "Verizon", "WFC": "Wells Fargo", "WMT": "Walmart",
    "XLK": "Technology Sector ETF", "XOM": "Exxon Mobil",
}

# Curated large/mid-cap universe used to compute "movers" locally, since a
# true whole-market screener isn't available through the free yfinance API.
# The page says so too.
MOVERS_UNIVERSE = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO", "AMD",
    "NFLX", "JPM", "V", "MA", "UNH", "JNJ", "PG", "KO", "PEP", "XOM", "CVX",
    "WMT", "HD", "DIS", "BAC", "CRM", "ORCL", "ADBE", "INTC", "QCOM", "TXN",
    "COST", "MCD", "NKE", "PFE", "ABBV", "TMO", "LIN", "CAT", "BA", "GE",
    "PYPL", "UBER", "SHOP", "ABNB", "SNOW", "PLTR", "COIN", "SOFI", "RIVN", "F",
]


def _quotes_from_download(frame: pd.DataFrame, tickers: list[str]) -> dict[str, dict]:
    """Turn yf.download's table (columns: ticker, then field) into plain quotes."""
    quotes = {}
    for ticker in tickers:
        if ticker not in frame.columns.get_level_values(0):
            continue
        rows = frame[ticker].dropna(subset=["Close"])
        if len(rows) < 2:
            continue
        price, previous = float(rows["Close"].iloc[-1]), float(rows["Close"].iloc[-2])
        if previous == 0:
            continue
        volume = rows["Volume"].iloc[-1]
        quotes[ticker] = {
            "price": price,
            "pct_change": (price - previous) / previous,
            "volume": 0 if pd.isna(volume) else int(volume),
        }
    return quotes


@st.cache_data(ttl=300, show_spinner=False)
def _fetch_quotes(tickers: tuple[str, ...]) -> dict[str, dict]:
    frame = yf.download(
        list(tickers), period="5d", interval="1d", group_by="ticker",
        auto_adjust=False, progress=False, threads=True,
    )
    quotes = {} if frame is None or frame.empty else _quotes_from_download(frame, list(tickers))
    if not quotes:
        raise LookupError("Yahoo returned no quotes")
    return quotes


def get_quotes(tickers: list[str]) -> dict[str, dict]:
    """
    Price, daily change and volume for many tickers in one batch.

    The home page used to request a full company profile for each of about
    65 tickers, one at a time. That was slow and easily rate-limited.
    """
    try:
        return _fetch_quotes(tuple(sorted(set(tickers))))
    except Exception:
        return {}


def _quote_rows(tickers: list[str]) -> list[dict]:
    quotes = get_quotes(tickers)
    return [{"ticker": t, "name": COMPANY_NAMES.get(t, t), **quotes[t]} for t in tickers if t in quotes]


def get_market_indices() -> list[dict]:
    """Latest level and daily % change for the four major US indices."""
    quotes = get_quotes(list(MARKET_INDICES.values()))
    return [{"name": name, "ticker": t, **quotes[t]} for name, t in MARKET_INDICES.items() if t in quotes]


def get_sector_performance() -> list[dict]:
    """Daily % change for each sector, using SPDR sector ETFs as stand-ins."""
    quotes = get_quotes(list(SECTOR_ETF_PROXIES.values()))
    rows = [{"sector": sector, "etf": etf, "pct_change": quotes[etf]["pct_change"]}
            for sector, etf in SECTOR_ETF_PROXIES.items() if etf in quotes]
    return sorted(rows, key=lambda r: r["pct_change"], reverse=True)


def get_market_movers(limit: int = 5) -> dict:
    """Gainers, losers and most active within MOVERS_UNIVERSE, not the whole market."""
    rows = _quote_rows(MOVERS_UNIVERSE)
    return {
        "gainers": sorted(rows, key=lambda r: r["pct_change"], reverse=True)[:limit],
        "losers": sorted(rows, key=lambda r: r["pct_change"])[:limit],
        "most_active": sorted(rows, key=lambda r: r["volume"], reverse=True)[:limit],
    }


@st.cache_data(ttl=600, show_spinner=False)
def get_market_pulse_news(limit: int = 6) -> list[dict]:
    """
    General market-wide headlines (not ticker-specific) used to give the
    homepage 'why' summary some real context. Uses Yahoo Finance's broad
    market RSS feed.
    """
    url = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EDJI,%5EIXIC&region=US&lang=en-US"
    try:
        parsed = feedparser.parse(url)
    except Exception:
        return []

    items = []
    for entry in parsed.entries[:limit]:
        title = entry.get("title", "")
        if not title:
            continue
        score = _analyzer.polarity_scores(title)
        items.append({
            "headline": title,
            "link": entry.get("link", ""),
            "sentiment": sentiment_label(score["compound"]),
        })
    return items


# ----------------------------------------------------------------------
# Watchlist and portfolio (one per visitor)
# ----------------------------------------------------------------------
# These live in st.session_state, which belongs to a single browser session.
# They used to be JSON files on the server, so on the public site every
# visitor read and edited the same list. The tradeoff is that a refresh
# clears them.

def load_watchlist() -> list[str]:
    return list(st.session_state.get("watchlist", []))


def add_to_watchlist(ticker: str) -> None:
    st.session_state["watchlist"] = sorted(set(load_watchlist()) | {ticker.upper()})


def remove_from_watchlist(ticker: str) -> None:
    st.session_state["watchlist"] = [t for t in load_watchlist() if t != ticker.upper()]


def load_portfolio() -> dict[str, float]:
    """{ticker: shares}"""
    return dict(st.session_state.get("portfolio", {}))


def save_portfolio(holdings: dict[str, float]) -> None:
    st.session_state["portfolio"] = {t.upper(): float(n) for t, n in holdings.items() if n > 0}


def get_watchlist_snapshot() -> list[dict]:
    """
    Current price + % change for every saved ticker. Deliberately NOT
    cached at this level — it always reflects the latest add/remove —
    while the underlying get_ticker_info() calls are still individually
    cached for 5 minutes, so this stays cheap.
    """
    rows = []
    for ticker in load_watchlist():
        info = get_ticker_info(ticker)
        if info is None:
            rows.append({"ticker": ticker, "name": ticker, "price": None, "pct_change": None})
            continue
        rows.append({
            "ticker": ticker,
            "name": info.get("shortName", ticker),
            "price": resolve_current_price(info),
            "pct_change": resolve_price_change_pct(info),
        })
    return rows


# ----------------------------------------------------------------------
# Explore
# ----------------------------------------------------------------------

EXPLORE_CATEGORIES = {
    "Top AI Companies": ["NVDA", "MSFT", "GOOGL", "META", "AMZN", "PLTR", "AVGO", "CRM", "ORCL", "IBM"],
    "Semiconductors": ["NVDA", "AMD", "AVGO", "TSM", "INTC", "QCOM", "TXN", "MU", "ASML", "LRCX"],
    "Largest Companies": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "BRK-B", "LLY", "TSLA", "V"],
    "Dividend Stocks": ["JNJ", "PG", "KO", "PEP", "VZ", "T", "XOM", "CVX", "MMM", "ABBV"],
    "Growth Stocks": ["NVDA", "TSLA", "SHOP", "PLTR", "CRWD", "NET", "DDOG", "SNOW", "UBER", "ABNB"],
    "Value Stocks": ["BRK-B", "JPM", "BAC", "WFC", "F", "GM", "T", "VZ", "INTC", "PFE"],
    "Popular ETFs": ["SPY", "QQQ", "VOO", "VTI", "ARKK", "XLK", "SCHD", "DIA", "IWM", "GLD"],
}


def get_explore_category(name: str) -> list[dict]:
    return _quote_rows(EXPLORE_CATEGORIES.get(name, []))


# ----------------------------------------------------------------------
# Portfolio analyzer
# ----------------------------------------------------------------------

def get_portfolio_snapshot(holdings: dict[str, float]) -> list[dict]:
    """Live price, sector, and market value for every saved holding."""
    rows = []
    for ticker, shares in holdings.items():
        info = get_ticker_info(ticker)
        if info is None:
            continue
        price = resolve_current_price(info)
        if price is None:
            continue
        rows.append({
            "ticker": ticker,
            "name": info.get("shortName", ticker),
            "sector": info.get("sector") or "Other",
            "shares": shares,
            "price": price,
            "market_value": shares * price,
            "beta": info.get("beta"),
            "pct_change": resolve_price_change_pct(info),
        })
    return rows
