"""Paper trading and accounts, against a temporary database."""
import threading
import uuid

import pytest

import auth
import database as db
import trading

db.init_db()


@pytest.fixture
def user():
    name = "u" + uuid.uuid4().hex[:10]
    return db.create_user(name, f"{name}@example.com", "!")["id"]


@pytest.fixture
def price(monkeypatch):
    prices = {"AAA": 100.0, "BBB": 50.0}
    monkeypatch.setattr(trading, "get_ticker_info",
                        lambda t: {"currentPrice": prices[t], "sector": "Energy"} if prices.get(t) else None)
    return prices


def cash(user):
    return db.get_user_by_id(user)["cash_balance"]


def test_average_cost_and_realized_gain(user, price):
    assert trading.place_trade(user, "BUY", "aaa", 10)[0]
    price["AAA"] = 120.0
    assert trading.place_trade(user, "BUY", "AAA", 10)[0]
    assert db.get_holdings(user)[0]["avg_price"] == pytest.approx(110)
    price["AAA"] = 130.0
    assert trading.place_trade(user, "SELL", "AAA", 5)[0]
    assert db.get_trade_history(user)[0]["realized_pl"] == pytest.approx(100)
    assert cash(user) == pytest.approx(5000 - 1000 - 1200 + 650)


def test_rejected_trades_change_nothing(user, price):
    for action, ticker, shares in [("BUY", "AAA", 51), ("SELL", "AAA", 1), ("BUY", "ZZZ", 1),
                                   ("BUY", "AAA", 0), ("BUY", "AAA", float("nan")), ("BUY", "", 1),
                                   ("BUY", "BBB", 0.00004)]:
        assert not trading.place_trade(user, action, ticker, shares)[0]
    assert cash(user) == 5000 and db.get_trade_history(user) == []


def test_selling_everything_removes_the_holding(user, price):
    trading.place_trade(user, "BUY", "AAA", 0.3)
    trading.place_trade(user, "SELL", "AAA", 0.1)
    trading.place_trade(user, "SELL", "AAA", 0.2)
    assert db.get_holdings(user) == []


def test_two_trades_at_once_cannot_spend_the_same_cash(user):
    results = []

    def buy():
        try:
            db.execute_trade(user, "AAA", "BUY", 30, 100.0)
            results.append("ok")
        except db.TradeError:
            results.append("refused")

    threads = [threading.Thread(target=buy) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == ["ok"] + ["refused"] * 4
    assert cash(user) == 2000


def test_missing_price_does_not_wipe_out_value(user, price):
    trading.place_trade(user, "BUY", "AAA", 10)
    price["AAA"] = None
    assert trading.get_portfolio_snapshot(user)["total_value"] == 5000


def test_lesson_progress_is_saved_once(user):
    db.complete_lesson(user, "pe")
    db.complete_lesson(user, "pe")
    assert db.get_completed_lessons(user) == {"pe"}


def test_signup_and_login(monkeypatch):
    monkeypatch.setattr(auth.st, "session_state", {})
    name = "n" + uuid.uuid4().hex[:8]
    assert auth.sign_up(name, f"{name}@example.com", "correct horse")[0]
    assert not auth.sign_up(name, "other@example.com", "correct horse")[0]
    assert not auth.log_in(name, "wrong password")[0]
    assert auth.log_in(name, "correct horse")[0]
    assert not auth.sign_up("guest_me", "g@example.com", "correct horse")[0]


def test_nobody_can_log_in_to_a_guest_account(monkeypatch):
    monkeypatch.setattr(auth.st, "session_state", {})
    auth.continue_as_guest()
    guest = auth.current_user()["username"]
    assert not auth.log_in(guest, "!")[0]
