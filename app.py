"""
app.py
Entry point. Routing + orchestration only — all rendering logic lives in
components.py, all data access in data.py, all AI/heuristic logic in ai.py.
"""

import streamlit as st
import pandas as pd

from components import (
    inject_custom_css, render_home_hero, render_company_header,
    render_company_facts, render_executive_summary, render_ai_summary, render_financial_snapshot,
    render_price_chart, render_news_section, render_score,
    render_financial_health, render_investment_thesis, render_competitor_table,
    render_index_cards, render_sector_performance, render_movers, render_market_pulse,
    render_main_nav, render_watchlist_page, render_explore_page,
    render_portfolio_summary, render_portfolio_help, render_sector_allocation_chart,
    render_largest_holdings, render_portfolio_insights, render_section_title,
    render_auth_page, render_disclaimer_gate, render_academy_header,
    render_trade_form, render_holdings_table, render_trade_history,
    render_badges, render_lessons, render_landing_page, run_staged, StagedLoader,
)
from data import (
    get_ticker_info, get_price_history, get_news, get_competitors_info,
    resolve_current_price, resolve_price_change_pct,
    get_market_indices, get_sector_performance, get_market_movers, get_market_pulse_news,
    load_watchlist, add_to_watchlist, remove_from_watchlist, get_watchlist_snapshot,
    EXPLORE_CATEGORIES, get_explore_category,
    load_portfolio, save_portfolio, get_portfolio_snapshot,
)
from ai import (
    generate_executive_summary, generate_score, company_facts,
    generate_financial_health, generate_investment_thesis, generate_market_pulse,
    generate_portfolio_scores, generate_portfolio_insights,
)
from utils import clean_ticker, format_market_cap, format_percent, format_ratio

import database as db
import auth
import lessons
import llm
import trading

st.set_page_config(page_title="MarketMind AI — Research, Learn, Explore", page_icon="📈", layout="wide")
inject_custom_css()
db.init_db()

if "experience" not in st.session_state:
    st.session_state["experience"] = None
if "page" not in st.session_state:
    st.session_state["page"] = "home"
if "ticker" not in st.session_state:
    st.session_state["ticker"] = None
if "price_range" not in st.session_state:
    st.session_state["price_range"] = "1Y"
if "auth_user" not in st.session_state:
    st.session_state["auth_user"] = None

# Optional: known peer groups for the competitor table. Extend as needed.
PEER_MAP = {
    "NVDA": ["AMD", "AVGO", "TSM"],
    "AAPL": ["MSFT", "GOOGL", "AMZN"],
    "TSLA": ["GM", "F", "RIVN"],
    "MSFT": ["AAPL", "GOOGL", "AMZN"],
    "AMD": ["NVDA", "INTC", "AVGO"],
    "GOOGL": ["META", "MSFT", "AMZN"],
    "AMZN": ["WMT", "MSFT", "GOOGL"],
    "META": ["GOOGL", "PINS", "SNAP"],
    "JPM": ["BAC", "WFC", "C"],
    "KO": ["PEP", "KDP", "MNST"],
    "NKE": ["LULU", "DECK", "ONON"],
    "COST": ["WMT", "TGT", "BJ"],
}


AI_SUMMARIES_PER_VISIT = 10


def groq_key() -> str | None:
    try:
        return st.secrets.get("GROQ_API_KEY")
    except Exception:  # Streamlit raises when no secrets file exists
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def cached_ai_summary(facts: str, _api_key: str) -> str:
    """Same facts, same summary, for a day. The underscore keeps the key out of the cache."""
    return llm.write_summary(facts, _api_key)


def render_ai_summary_button(ticker: str, info: dict) -> None:
    key = groq_key()
    if not key:
        return
    if st.button("Explain this company with AI", key="ai_summary"):
        used = st.session_state.get("ai_summaries", 0)
        if used >= AI_SUMMARIES_PER_VISIT:
            st.info("You've reached this visit's limit for AI summaries. Everything else still works.")
            return
        st.session_state["ai_summaries"] = used + 1
        try:
            with st.spinner("Writing a summary and checking its numbers..."):
                render_ai_summary(cached_ai_summary(company_facts(info), key))
        except llm.SummaryError as error:
            st.warning(f"{error} The summary above comes straight from the data.")


def go_home():
    st.session_state["page"] = "home"
    st.session_state["ticker"] = None
    st.session_state["price_range"] = "1Y"


def render_ai_question(ticker: str, info: dict) -> None:
    key = groq_key()
    if not key:
        return
    with st.form(f"ask_{ticker}"):
        question = st.text_input("Ask AI about this company", max_chars=llm.MAX_QUESTION,
                                 placeholder="How does this company make money?")
        asked = st.form_submit_button("Ask")
    if not asked or not question.strip():
        return
    used = st.session_state.get("ai_summaries", 0)
    if used >= AI_SUMMARIES_PER_VISIT:
        st.info("You've reached this visit's limit for AI answers. Everything else still works.")
        return
    st.session_state["ai_summaries"] = used + 1
    try:
        with st.spinner("Answering and checking the numbers..."):
            answer = llm.answer_question(question, company_facts(info), key)
        st.caption("AI answer, based only on this page's company data. It can be wrong.")
        st.text(answer)
    except llm.SummaryError as error:
        st.warning(str(error))


def render_company_page(ticker: str):
    loader = StagedLoader()
    loader.advance(0)
    info = loader.run_stage(
        "Initialization — Pulling real-time quote and identifiers...",
        lambda: get_ticker_info(ticker),
    )

    if info is None:
        loader.done()
        st.error("Yahoo Finance didn't return a price for that. Search by ticker symbol, like AAPL for Apple. If the symbol is right, try again in a minute.")
        if st.button("← Back to search"):
            go_home()
            st.rerun()
        return

    loader.advance(30)
    hist = loader.run_stage(
        "Data Retrieval — Fetching price history and financial statements...",
        lambda: get_price_history(ticker, st.session_state["price_range"]),
    )

    loader.advance(60)
    news = loader.run_stage(
        "Intelligence — Scanning news and analyst sentiment...",
        lambda: get_news(ticker, company_name=info.get("shortName", ticker)),
    )

    loader.advance(85)
    summary, score, health, thesis = loader.run_stage(
        "Compilation — Structuring the final research report...",
        lambda: (
            generate_executive_summary(info),
            generate_score(info),
            generate_financial_health(info),
            generate_investment_thesis(info),
        ),
    )
    loader.done()

    ticker_upper = ticker.upper()
    on_watchlist = ticker_upper in load_watchlist()

    top_left, watch_col, back_col = st.columns([5, 2, 1])
    with watch_col:
        watch_label = "★ On Watchlist" if on_watchlist else "☆ Add to Watchlist"
        if st.button(watch_label, width="stretch", key="watchlist_toggle"):
            if on_watchlist:
                remove_from_watchlist(ticker_upper)
            else:
                add_to_watchlist(ticker_upper)
            st.rerun()
    with back_col:
        if st.button("← New search", width="stretch"):
            go_home()
            st.rerun()

    price = resolve_current_price(info)
    pct_change = resolve_price_change_pct(info)

    render_company_header(info, ticker, price, pct_change)
    render_company_facts(info)

    render_executive_summary(summary)
    render_ai_summary_button(ticker_upper, info)
    render_ai_question(ticker_upper, info)

    render_financial_snapshot(info, price, pct_change)

    render_price_chart(hist, st.session_state["price_range"])

    render_news_section(news)

    render_score(score)

    render_financial_health(health)

    render_investment_thesis(thesis["bull"], thesis["bear"], thesis["watch"])

    peers = PEER_MAP.get(ticker_upper)
    if peers:
        peer_data = get_competitors_info(peers + [ticker_upper])
        rows = []
        for entry in peer_data:
            pi = entry["info"]
            rows.append({
                "Ticker": entry["ticker"],
                "Market Cap": format_market_cap(pi.get("marketCap")),
                "Revenue Growth": format_percent(pi.get("revenueGrowth"), 1),
                "Profit Margin": format_percent(pi.get("profitMargins"), 1),
                "P/E": format_ratio(pi.get("trailingPE")),
                "Score": generate_score(pi)["label"],
            })
        render_competitor_table(rows)


def render_home_page():
    query = render_home_hero()
    if query:
        st.session_state["ticker"] = clean_ticker(query) or query.upper()
        st.session_state["page"] = "company"
        st.session_state["price_range"] = "1Y"
        st.rerun()
        return

    _, toggle_col, _ = st.columns([1, 2, 1])
    with toggle_col:
        show_dashboard = st.toggle("Show today's market", value=st.session_state.get("show_dashboard", True))
        st.session_state["show_dashboard"] = show_dashboard

    if show_dashboard:
        indices, sectors, movers, pulse_news = run_staged([
            ("Initialization — Pulling major index quotes...", get_market_indices),
            ("Sector Scan — Reading sector-level performance...", get_sector_performance),
            ("Market Scan — Ranking today's gainers, losers, and most active...", get_market_movers),
            ("Compilation — Structuring today's market pulse...", get_market_pulse_news),
        ])
        pulse_summary = generate_market_pulse(indices, sectors, pulse_news)
        render_market_pulse(pulse_summary)
        render_index_cards(indices)
        render_sector_performance(sectors)
        render_movers(movers)


def render_explore():
    def _load_categories():
        return {name: get_explore_category(name) for name in EXPLORE_CATEGORIES}

    def _load_trending():
        return get_market_movers(limit=10)

    cat_data, movers = run_staged([
        ("Scanning categories — AI, semiconductors, dividends, and more...", _load_categories),
        ("Ranking trending movers...", _load_trending),
    ])
    categories = {"Trending Today": movers["gainers"], **cat_data}
    render_explore_page(categories)


def render_portfolio():
    render_section_title("Portfolio Analyzer")
    st.caption("Add your tickers and share counts, then save. The list stays in this browser session and isn't stored.")

    holdings = load_portfolio()
    rows = [{"Ticker": t, "Shares": n} for t, n in holdings.items()] or [{"Ticker": "", "Shares": 0.0}]
    df = pd.DataFrame(rows)
    edited = st.data_editor(df, num_rows="dynamic", width="stretch", key="portfolio_editor")

    if st.button("Save & Calculate", type="primary"):
        new_holdings = {}
        for _, row in edited.iterrows():
            ticker = clean_ticker(row["Ticker"])
            shares = row["Shares"]
            try:
                shares = float(shares)
            except (TypeError, ValueError):
                shares = 0
            if ticker and shares > 0:
                new_holdings[ticker] = new_holdings.get(ticker, 0) + shares
        save_portfolio(new_holdings)
        st.rerun()

    if holdings:
        with st.spinner("Calculating portfolio..."):
            snapshot = get_portfolio_snapshot(holdings)
        missing = sorted(set(holdings) - {r["ticker"] for r in snapshot})
        if missing:
            st.warning(f"No price found for {', '.join(missing)}, so the totals below leave them out.")
        if snapshot:
            total_value = sum(r["market_value"] for r in snapshot)
            scores = generate_portfolio_scores(snapshot, total_value)
            render_portfolio_summary(total_value, scores)
            render_portfolio_help()
            render_sector_allocation_chart(snapshot)
            render_largest_holdings(snapshot, total_value)
            insights = generate_portfolio_insights(snapshot, total_value)
            render_portfolio_insights(insights)


def render_academy():
    """Logged out: sign-in page. No disclaimer yet: disclaimer. Otherwise: Learn."""
    user = auth.current_user()
    if user and db.get_user_by_id(user["id"]) is None:  # the demo database was reset
        auth.log_out()
        user = None

    if user is None:
        render_auth_page()
        return

    if not user["disclaimer_accepted"]:
        render_disclaimer_gate()
        return

    logout_col = st.columns([6, 1])[1]
    with logout_col:
        if st.button("Log Out", width="stretch"):
            auth.log_out()
            st.rerun()

    with st.spinner("Loading your account..."):
        snapshot = trading.get_portfolio_snapshot(user["id"])
    trades = db.get_trade_history(user["id"])
    badge_slot = st.empty()  # filled last, so a badge earned on this run shows up

    lessons_tab, trading_tab = st.tabs(["Lessons", "Paper Trading"])
    with lessons_tab:
        render_lessons(db.get_completed_lessons(user["id"]), lambda lesson_id: db.complete_lesson(user["id"], lesson_id))
    with trading_tab:
        render_paper_trading(user, snapshot, trades)

    with badge_slot.container():
        render_badges(lessons.earned_badges(db.get_completed_lessons(user["id"]), trades, snapshot["rows"]))


def render_paper_trading(user: dict, snapshot: dict, trades: list[dict]):
    render_academy_header(user["username"], snapshot["cash_balance"], snapshot["total_value"])

    # The page reruns after a trade, so the message has to survive one rerun.
    message = st.session_state.pop("trade_message", None)
    if message:
        st.success(message)

    action, ticker, shares, submitted = render_trade_form()
    if submitted:
        with st.spinner("Getting the latest price..."):
            success, message = trading.place_trade(user["id"], action, ticker, shares)
        if success:
            st.session_state["trade_message"] = message
            st.rerun()
        st.error(message)

    render_holdings_table(snapshot["rows"])
    if snapshot["rows"]:
        # Score the invested part only. Counting cash made one stock look diversified.
        scores = generate_portfolio_scores(snapshot["rows"], snapshot["holdings_value"])
        render_portfolio_summary(snapshot["holdings_value"], scores, label="Invested")
        render_portfolio_help()
        render_sector_allocation_chart(snapshot["rows"])
        render_portfolio_insights(generate_portfolio_insights(snapshot["rows"], snapshot["holdings_value"]))
    render_trade_history(trades)


# ----------------------------------------------------------------------
# Routing
# ----------------------------------------------------------------------

experience = st.session_state["experience"]

if experience is None:
    render_landing_page()

elif experience == "research":
    render_main_nav("research", st.session_state["page"], len(load_watchlist()), len(load_portfolio()))

    if st.session_state["page"] == "watchlist":
        rows = get_watchlist_snapshot()
        render_watchlist_page(rows)
    elif st.session_state["page"] == "portfolio":
        render_portfolio()
    elif st.session_state["page"] == "company" and st.session_state.get("ticker"):
        render_company_page(st.session_state["ticker"])
    else:
        render_home_page()

elif experience == "learn":
    render_main_nav("learn", st.session_state["page"])
    render_academy()

elif experience == "explore":
    render_main_nav("explore", st.session_state["page"])
    render_explore()
