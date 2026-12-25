# MarketMind AI

Company research that shows its work, plus lessons and paper trading for people new to investing.

**Live app:** https://mmai-research.streamlit.app (free hosting, so the first load can take a minute)

For education only, not financial advice.

## What it does

- **Research:** key numbers, a price chart, headline sentiment, peer comparison, and a 0-100 score that lists every point it added or took away.
- **Learn:** six short lessons with quizzes and badges, and $5,000 of virtual cash to trade at real market prices. Guests can start without an account.
- **Explore:** stocks and ETFs grouped by theme, plus the day's biggest moves among 50 large companies.

## Is there AI in it?

Partly. The score, bull and bear points and lessons are ordinary Python rules in `ai.py` and `lessons.py`. Headline sentiment uses VADER, which scores words.

An optional button asks a language model (through Groq) to explain a company. The model sees only the facts on the page, and its answer is discarded if it contains a number that isn't in those facts. This catches invented numbers, not every wrong sentence. Without a `GROQ_API_KEY`, the button is hidden.

## Run it

```bash
git clone https://github.com/n1kkycodez/marketmind-aiFV.git
cd marketmind-aiFV
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

To turn on AI summaries, create `.streamlit/secrets.toml`, which Git ignores:

```toml
GROQ_API_KEY = "your key"
```

## Test it

```bash
pip install pytest
python -m pytest
```

The same tests run on GitHub after every push. They use fake market data, so they don't check that Yahoo Finance or Groq is up.

## How it fits together

| File | Job |
|---|---|
| `app.py` | Decides which page to show |
| `components.py` | Draws everything on screen |
| `data.py` | Gets prices and news, and caches them |
| `ai.py` | Score, summary and bull/bear rules |
| `llm.py` | Optional AI summary and its number check |
| `lessons.py` | Lessons, quizzes and badge rules |
| `trading.py`, `database.py` | Paper trades, stored in SQLite |
| `auth.py` | Accounts and guest access |

## Limitations

- Prices come from Yahoo Finance through `yfinance`, an unofficial library. They can be delayed or temporarily unavailable.
- The score's weights are my judgment. They haven't been tested against later returns.
- Streamlit's free hosting can wipe the SQLite file on a restart, so accounts can reset.
- Watchlists and portfolios clear when you refresh the page.
- There is no password reset, because a safe one needs an email service. Login attempts aren't rate-limited.
- Trades use the latest available price, even when the market is closed.

## Ask AI

With a `GROQ_API_KEY` set, a company page also has a question box. The model gets only that page's company data, and an answer with a number that isn't in the data is discarded. The check can't catch every wrong sentence.

## AI assistance

I built the first versions and used AI coding tools, including Claude, along the way. Claude wrote most of the v3.1 update: the fixes, tests, lessons and AI summary check.
