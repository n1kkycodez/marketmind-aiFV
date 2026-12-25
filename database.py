"""
database.py
Persistent storage for MarketMind Academy (paper trading). SQLite via the
Python standard library — no server to run, one file (academy.db) that
lives next to app.py. On Streamlit Community Cloud that file can be wiped when the
app restarts, so the site tells people their account may reset.

Scaling note: SQLite is genuinely fine for a single-server app with a
modest number of concurrent users. If Academy grows into a real hosted
multi-user product, the natural next step is Postgres — the function
signatures below (each takes/returns plain dicts) are written so that
swap wouldn't require touching any calling code, just this file's guts.
"""

from __future__ import annotations
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone

# Tests point this at a temporary file.
DB_PATH = Path(os.environ.get("MARKETMIND_DB", Path(__file__).parent / "academy.db"))

STARTING_CASH = 5000.00


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Creates all tables if they don't exist yet. Safe to call every run."""
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                cash_balance REAL NOT NULL DEFAULT 5000.00,
                disclaimer_accepted INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                ticker TEXT NOT NULL,
                shares REAL NOT NULL,
                avg_price REAL NOT NULL,
                UNIQUE(user_id, ticker)
            );

            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                ticker TEXT NOT NULL,
                action TEXT NOT NULL,
                shares REAL NOT NULL,
                price REAL NOT NULL,
                realized_pl REAL,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS lesson_progress (
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                lesson_id TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                PRIMARY KEY (user_id, lesson_id)
            );
        """)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ----------------------------------------------------------------------
# Users
# ----------------------------------------------------------------------

def create_user(username: str, email: str, password_hash: str) -> dict | None:
    """Returns the new user row, or None if username/email already taken."""
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, email, password_hash, cash_balance, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (username, email, password_hash, STARTING_CASH, _now()),
            )
            user_id = cur.lastrowid
        return get_user_by_id(user_id)
    except sqlite3.IntegrityError:
        return None


def get_user_by_username(username: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None


def get_user_by_email(email: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def accept_disclaimer(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE users SET disclaimer_accepted = 1 WHERE id = ?", (user_id,))


# ----------------------------------------------------------------------
# Holdings
# ----------------------------------------------------------------------

def get_holdings(user_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM holdings WHERE user_id = ?", (user_id,)).fetchall()
        return [dict(r) for r in rows]


# ----------------------------------------------------------------------
# Trades
# ----------------------------------------------------------------------

class TradeError(Exception):
    """A trade the account can't make. The message is shown to the user."""


def execute_trade(user_id: int, ticker: str, action: str, shares: float, price: float) -> float | None:
    """
    Move the cash, change the holding and log the trade in one transaction.

    These used to be three separate commits. A crash between them could take
    the cash without adding the shares, and two quick clicks could spend the
    same cash twice. BEGIN IMMEDIATE locks the database before the balance is
    read, so a second trade has to wait for the first.

    Returns the realized profit or loss for a sale, None for a purchase.
    """
    amount = round(shares * price, 2)
    if amount < 0.01:
        raise TradeError("That trade is worth less than one cent.")

    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        cash = conn.execute("SELECT cash_balance FROM users WHERE id = ?", (user_id,)).fetchone()["cash_balance"]
        held = conn.execute(
            "SELECT shares, avg_price FROM holdings WHERE user_id = ? AND ticker = ?", (user_id, ticker)
        ).fetchone()
        realized = None

        if action == "BUY":
            if amount > cash:
                raise TradeError(f"Not enough cash. This trade costs {amount:,.2f}, you have {cash:,.2f}.")
            old_shares, old_avg = (held["shares"], held["avg_price"]) if held else (0, 0)
            total = round(old_shares + shares, 6)
            # Weighted-average cost: what you paid in total / shares you own.
            average = (old_shares * old_avg + shares * price) / total
            conn.execute("""
                INSERT INTO holdings (user_id, ticker, shares, avg_price) VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, ticker) DO UPDATE SET shares = excluded.shares, avg_price = excluded.avg_price
            """, (user_id, ticker, total, average))
            cash -= amount
        elif action == "SELL":
            owned = held["shares"] if held else 0
            if shares > owned:
                raise TradeError(f"You only hold {owned:g} shares of {ticker}.")
            realized = round((price - held["avg_price"]) * shares, 2)
            left = round(owned - shares, 6)
            if left > 0:
                conn.execute("UPDATE holdings SET shares = ? WHERE user_id = ? AND ticker = ?", (left, user_id, ticker))
            else:
                conn.execute("DELETE FROM holdings WHERE user_id = ? AND ticker = ?", (user_id, ticker))
            cash += amount
        else:
            raise ValueError(f"Unknown action: {action}")

        conn.execute("UPDATE users SET cash_balance = ? WHERE id = ?", (round(cash, 2), user_id))
        conn.execute(
            "INSERT INTO trades (user_id, ticker, action, shares, price, realized_pl, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, ticker, action, shares, price, realized, _now()),
        )
    return realized


def get_trade_history(user_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM trades WHERE user_id = ? ORDER BY timestamp DESC", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


# ----------------------------------------------------------------------
# Lessons
# ----------------------------------------------------------------------

def complete_lesson(user_id: int, lesson_id: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO lesson_progress (user_id, lesson_id, completed_at) VALUES (?, ?, ?)",
            (user_id, lesson_id, _now()),
        )


def get_completed_lessons(user_id: int) -> set[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT lesson_id FROM lesson_progress WHERE user_id = ?", (user_id,)).fetchall()
        return {r["lesson_id"] for r in rows}
