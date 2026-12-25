"""
ai.py
The scoring and text rules behind MarketMind. Everything here is ordinary
Python: same input, same output, no model. The one place a language model is
used is llm.py.
"""

from __future__ import annotations
import re
from datetime import datetime, timezone

from utils import format_currency, format_market_cap, format_percent, format_ratio, safe_get

# "Apple Inc. designs..." must not be cut after "Inc."
_ABBREVIATION = re.compile(r"\b(?:Inc|Corp|Co|Ltd|Cos|LP|L\.P|N\.V|S\.A|plc|U\.S|St|Dr|Mr|Ms|No|vs|e\.g|i\.e)\.$", re.I)


def first_sentence(text: str) -> str:
    """The first sentence of a company description, minding abbreviations."""
    for match in re.finditer(r"[.!?](?=\s+[A-Z(])", text):
        sentence = text[:match.end()]
        if not _ABBREVIATION.search(sentence):
            return sentence
    return text


def generate_executive_summary(info: dict) -> str:
    name = safe_get(info, "longName", "This company")
    description = safe_get(info, "longBusinessSummary", "")
    parts = [first_sentence(description) if description else f"{name} has no description on Yahoo Finance."]

    if info.get("marketCap"):
        parts.append(f"It is worth {format_market_cap(info['marketCap'])} on the market.")
    growth, margin = info.get("revenueGrowth"), info.get("profitMargins")
    if growth is not None:
        direction = "grew" if growth >= 0 else "shrank"
        parts.append(f"Revenue {direction} {abs(growth) * 100:.1f}% in the latest quarter compared with a year earlier.")
    if margin is not None:
        if margin >= 0:
            parts.append(f"It keeps about {margin * 100:.1f} cents of each dollar of sales as profit.")
        else:
            parts.append(f"It loses about {abs(margin) * 100:.1f} cents on each dollar of sales.")
    return " ".join(parts)


def generate_score(info: dict) -> dict:
    """
    A 0-100 score that starts at 50 and shows every point added or removed.

    The weights are judgment calls. They haven't been tested against later
    stock returns, so the score describes the numbers and predicts nothing.
    Returns score None when there is too little data, as with most ETFs.
    """
    parts = []

    growth = info.get("revenueGrowth")
    if growth is not None:
        parts.append(("Revenue growth", max(-20, min(20, growth * 100)), format_percent(growth, 1)))

    margin = info.get("profitMargins")
    if margin is not None:
        parts.append(("Profit margin", max(-15, min(15, margin * 50)), format_percent(margin, 1)))

    pe = info.get("trailingPE")
    if pe is not None and pe > 0:
        parts.append(("Price vs. earnings", 12 if pe < 15 else -12 if pe > 40 else 0, f"P/E {format_ratio(pe, 1)}"))

    if len(parts) < 2:
        return {"score": None, "label": "Not enough data", "parts": []}

    opinion = (info.get("recommendationKey") or "").lower()
    points = {"strong_buy": 15, "buy": 8, "hold": 0, "sell": -8, "underperform": -8, "strong_sell": -15}
    if opinion in points:
        parts.append(("Analyst opinion", points[opinion], opinion.replace("_", " ").capitalize()))

    parts = [{"name": n, "points": round(p), "detail": d} for n, p, d in parts]
    score = max(0, min(100, 50 + sum(p["points"] for p in parts)))
    label = "Strong" if score >= 65 else "Mixed" if score >= 40 else "Weak"
    return {"score": score, "label": label, "parts": parts}


def generate_financial_health(info: dict) -> dict[str, float | None]:
    """Rough 0.5-5 star scores. None means Yahoo has no figure, not a bad one."""
    def stars(value):
        return max(0.5, min(5.0, value))

    growth, margin = info.get("revenueGrowth"), info.get("profitMargins")
    debt, pe = info.get("debtToEquity"), info.get("trailingPE")
    return {
        "Revenue Growth": None if growth is None else stars(3 + growth * 10),
        "Profitability": None if margin is None else stars(3 + margin * 10),
        "Balance Sheet": None if debt is None else stars(4 - debt / 100),
        "Valuation": None if pe is None or pe <= 0 else stars(5 - pe / 20),
    }


def generate_investment_thesis(info: dict) -> dict[str, list[str]]:
    """Bull and bear points. Each one appears only when this company's numbers support it."""
    bull, bear, watch = [], [], []

    growth = info.get("revenueGrowth")
    if growth is not None:
        if growth >= 0.10:
            bull.append(f"Revenue grew {growth * 100:.1f}% from a year earlier.")
        elif growth < 0:
            bear.append(f"Revenue fell {abs(growth) * 100:.1f}% from a year earlier.")

    margin = info.get("profitMargins")
    if margin is not None:
        if margin >= 0.15:
            bull.append(f"It keeps {margin * 100:.1f}% of sales as profit.")
        elif margin < 0:
            bear.append(f"It is losing money, with a profit margin of {margin * 100:.1f}%.")
        elif margin < 0.05:
            bear.append(f"Its profit margin is thin at {margin * 100:.1f}%.")

    cash = info.get("freeCashflow")
    if cash:
        if cash > 0:
            bull.append(f"It produced {format_market_cap(cash)} in free cash flow over the past year.")
        else:
            bear.append(f"It used up {format_market_cap(abs(cash))} more cash than it brought in over the past year.")

    pe, forward = info.get("trailingPE"), info.get("forwardPE")
    if pe is not None and pe > 40:
        bear.append(f"The price is {pe:.0f} times yearly earnings, so a lot of growth is already expected.")
    if pe and forward and 0 < forward < pe * 0.85:
        bull.append(f"Analysts expect earnings to rise: the P/E is {pe:.1f} on past earnings and {forward:.1f} on forecasts.")

    # Banks borrow as part of the business, so this ratio misleads for them.
    debt = info.get("debtToEquity")
    if debt is not None and info.get("sector") != "Financial Services":
        if debt < 50:
            bull.append(f"Debt is low, at {debt:.0f}% of shareholders' equity.")
        elif debt > 150:
            bear.append(f"Debt is high, at {debt:.0f}% of shareholders' equity.")

    beta = info.get("beta")
    if beta is not None and beta > 1.5:
        bear.append(f"The stock has swung more than the market, with a beta of {beta:.2f}.")

    earnings = info.get("earningsTimestampStart") or info.get("earningsTimestamp")
    if earnings and earnings > datetime.now(timezone.utc).timestamp():
        when = datetime.fromtimestamp(earnings, timezone.utc)
        watch.append(f"Next earnings report: around {when:%B} {when.day}, {when.year}.")
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    high, low = info.get("fiftyTwoWeekHigh"), info.get("fiftyTwoWeekLow")
    if price and high and price >= high * 0.95:
        watch.append(f"It trades within 5% of its 52-week high of {format_currency(high)}.")
    elif price and low and price <= low * 1.05:
        watch.append(f"It trades within 5% of its 52-week low of {format_currency(low)}.")
    target, analysts = info.get("targetMeanPrice"), info.get("numberOfAnalystOpinions")
    if price and target and analysts:
        watch.append(f"The average target from {analysts} analysts is {format_currency(target)}, against a price of {format_currency(price)}.")

    return {"bull": bull, "bear": bear, "watch": watch}


def company_facts(info: dict) -> str:
    """The only information the language model is given."""
    lines = {
        "Company": info.get("longName"), "Sector": info.get("sector"), "Industry": info.get("industry"),
        "Market cap": format_market_cap(info.get("marketCap")),
        "Revenue, past 12 months": format_market_cap(info.get("totalRevenue")),
        "Revenue growth from a year earlier": format_percent(info.get("revenueGrowth"), 1),
        "Profit margin": format_percent(info.get("profitMargins"), 1),
        "P/E ratio": format_ratio(info.get("trailingPE"), 1),
        "Debt as a percentage of equity": format_ratio(info.get("debtToEquity"), 1),
        "Description": (info.get("longBusinessSummary") or "")[:1500],
    }
    return "\n".join(f"{k}: {v}" for k, v in lines.items() if v and v != "—")


def generate_market_pulse(indices: list[dict], sectors: list[dict], news: list[dict]) -> str:
    """
    A short market recap. It puts sector moves next to real headlines, but it
    doesn't claim that a headline caused a move.
    """
    if not indices:
        return "Market data is unavailable right now."

    spx = next((i for i in indices if i["ticker"] == "^GSPC"), indices[0])
    move = spx["pct_change"] or 0
    direction = "up" if move >= 0 else "down"

    sorted_sectors = sorted(
        [s for s in sectors if s["pct_change"] is not None],
        key=lambda s: s["pct_change"], reverse=True,
    )
    lead_line = ""
    if sorted_sectors:
        best = sorted_sectors[0]
        worst = sorted_sectors[-1]
        lead_line = (
            f" {best['sector']} led the way at {best['pct_change']*100:+.1f}%, "
            f"while {worst['sector']} lagged at {worst['pct_change']*100:+.1f}%."
        )

    news_line = ""
    if news:
        positive = sum(1 for n in news if n["sentiment"] == "Positive")
        negative = sum(1 for n in news if n["sentiment"] == "Negative")
        if positive > negative:
            tone = "Headlines lean constructive"
        elif negative > positive:
            tone = "Headlines lean cautious"
        else:
            tone = "Headlines are mixed"
        top_headline = news[0]["headline"]
        news_line = f" {tone}, including: \u201c{top_headline}\u201d"

    return f"The {spx['name']} is {direction} {abs(move) * 100:.1f}% in the latest session.{lead_line}{news_line}"


def generate_portfolio_scores(rows: list[dict], total_value: float) -> dict:
    """
    Diversification / concentration / risk, all 0-100.

    - Diversification: derived from the Herfindahl-Hirschman Index (HHI) of
      position weights — a standard concentration measure. Low HHI (many
      similarly-sized positions) -> high diversification score.
    - Concentration: simply the largest single position's weight, as a
      percentage — the most direct, interpretable "how exposed am I to one
      name" number.
    - Risk: a weighted average of each holding's beta (yfinance-reported),
      rescaled to 0-100 around beta=1.0 as "market-average risk" (~50).
      This is a rough proxy, not a full risk model — swap for something
      more rigorous (factor exposures, volatility, drawdown) later if
      needed.
    """
    if not rows or total_value <= 0:
        return {"diversification": 0, "concentration": 0, "risk": 0}

    weights = [r["market_value"] / total_value for r in rows]
    hhi = sum(w ** 2 for w in weights)
    diversification = max(0, min(100, (1 - hhi) * 100))
    concentration = max(weights) * 100

    weighted_beta = sum(
        (r["beta"] or 1.0) * (r["market_value"] / total_value) for r in rows
    )
    risk = max(0, min(100, weighted_beta * 50))

    return {
        "diversification": round(diversification),
        "concentration": round(concentration),
        "risk": round(risk),
    }


def generate_portfolio_insights(rows: list[dict], total_value: float) -> list[str]:
    """Rule-based observations about concentration and sector exposure."""
    if not rows or total_value <= 0:
        return ["Add holdings above to see personalized insights."]

    insights = []

    top = max(rows, key=lambda r: r["market_value"])
    top_weight = top["market_value"] / total_value
    if top_weight > 0.4:
        insights.append(
            f"About {top_weight * 100:.0f}% of your portfolio is in {top['name']} ({top['ticker']})."
        )

    sector_totals: dict[str, float] = {}
    for r in rows:
        sector_totals[r["sector"]] = sector_totals.get(r["sector"], 0) + r["market_value"]

    if sector_totals:
        top_sector, top_sector_value = max(sector_totals.items(), key=lambda kv: kv[1])
        sector_weight = top_sector_value / total_value
        if sector_weight > 0.5:
            insights.append(
                f"You are heavily concentrated in {top_sector} ({sector_weight * 100:.0f}% of your portfolio)."
            )

        major_sectors = ["Healthcare", "Financial Services", "Energy", "Consumer Defensive"]
        for sector in major_sectors:
            weight = sector_totals.get(sector, 0) / total_value
            if weight < 0.03:
                insights.append(
                    f"You own very little {sector}."
                )
                break  # flag one under-weighted sector at a time, not a wall of text

    if len(rows) < 5:
        insights.append(
            "A small number of holdings means each one has a big effect on your total."
        )

    if not insights:
        insights.append("Your portfolio looks reasonably diversified across holdings and sectors.")

    return insights
