"""Runs the real pages in Streamlit's own test runner, with fake market data."""
import pandas as pd
import pytest

testing = pytest.importorskip("streamlit.testing.v1")

import data

INFO = {"longName": "Test Co", "shortName": "Test Co", "currentPrice": 100.0, "previousClose": 98.0,
        "marketCap": 5e10, "revenueGrowth": 0.2, "profitMargins": 0.2, "trailingPE": 20.0, "sector": "Energy"}


@pytest.fixture
def app(monkeypatch):
    history = pd.DataFrame({"Date": pd.date_range("2026-01-01", periods=5), "Close": [95, 97, 96, 99, 100]})
    monkeypatch.setattr(data, "get_ticker_info", lambda t: dict(INFO))
    monkeypatch.setattr(data, "get_price_history", lambda t, r="1Y": history)
    monkeypatch.setattr(data, "get_news", lambda *a, **k: [])
    monkeypatch.setattr(data, "get_market_pulse_news", lambda *a, **k: [])
    monkeypatch.setattr(data, "get_quotes",
                        lambda ts: {t: {"price": 100.0, "pct_change": 0.01, "volume": 10} for t in ts})
    return testing.AppTest.from_file("../app.py", default_timeout=30).run()


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception
    return app


def test_landing_page(app):
    assert not app.exception


def test_research_and_explore(app):
    click(app, "Enter Research")
    app.text_input(key="home_search").set_value("aapl").run()
    assert not app.exception
    assert app.session_state["ticker"] == "AAPL"
    click(app, "🔍 Explore")
    click(app, "View")
    assert app.session_state["experience"] == "research"
    assert app.session_state["page"] == "company"


def test_guest_can_reach_lessons(app):
    click(app, "Enter Learn")
    click(app, "Start as a guest")
    app.checkbox[0].check().run()
    click(app, "Continue")
    assert any(b.label == "Check answer" for b in app.button)
