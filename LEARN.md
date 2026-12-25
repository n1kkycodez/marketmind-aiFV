# Explaining MarketMind in an interview

Read `trading.py`, `database.py` (`execute_trade`), `ai.py` (`generate_score`) and `llm.py` first. They hold the best stories.

## What changed in v3.1, and why

| Problem | Fix |
|---|---|
| Every visitor shared one watchlist and portfolio file | Each browser session has its own |
| Anyone who knew a username and email could reset that password | Removed the reset |
| A trade was several separate saves, so quick clicks could spend cash twice | One locked transaction |
| Bull and bear points were the same for every company | Each point needs a number behind it |
| "Confidence: 20%" was really the score | Shows the score and its parts |
| Funds got a rating despite having no company data | Shows "Not enough data" |
| "Apple Inc." was cut off as a full sentence | Sentence splitting knows abbreviations |
| The home page made about 65 separate requests | One batch for prices |
| "View" in Explore did nothing | Opens the company page |
| Cash made a one-stock portfolio look diversified | Scores the invested part only |

## Questions to practice

**What was the hardest bug?**
Two trades at once could both read the same balance. `BEGIN IMMEDIATE` makes the second trade wait. A test fires five trades at once and checks that only one succeeds.

**How do you stop the AI from making things up?**
I limit what it sees and reject numbers that aren't in the data. It can still word something wrongly, so the page labels it as AI.

**Does your score predict returns?**
I haven't tested that, and the page says so. It summarizes current numbers.

**How would you scale it?**
Move SQLite to a hosted Postgres database, use a licensed price feed, and add email resets and login limits.

**Why session state instead of the database for watchlists?**
Visitors can use it without an account. The cost is losing it on refresh.

## Make it yours

1. Change one score weight, predict which test breaks, then run the tests.
2. Write a seventh lesson and its quiz.
3. Add peers for three companies you follow in `PEER_MAP`.
4. Watch three classmates use the site and fix the first thing that confuses them.
