"""
lessons.py
Short lessons for MarketMind Learn, each with one quiz question.
Plain data and small functions: no Streamlit here, so it is easy to test.
"""

from __future__ import annotations

LESSONS = [
    {
        "id": "shares",
        "title": "What you own when you buy a share",
        "body": [
            "A share is a small piece of a company. If a company has 1,000 shares and you own 10, you own 1% of it.",
            "The share price alone doesn't tell you how big a company is. Market cap does: share price times the number of shares.",
        ],
        "example": "Company A has 1 million shares at $200. Company B has 100 million shares at $20. B's share is cheaper, but B is worth $2 billion and A is worth $200 million.",
        "question": "A stock costs $5 a share. What does that tell you about the company's size?",
        "options": ["It must be a small company", "Nothing until you know how many shares exist", "It must be cheaper than a $50 stock"],
        "answer": 1,
        "why": "Size is price times share count. A low price with billions of shares can still be a huge company.",
    },
    {
        "id": "pe",
        "title": "What a P/E ratio says",
        "body": [
            "The price-to-earnings ratio divides the share price by yearly profit per share. A P/E of 20 means investors pay $20 for each $1 of yearly profit.",
            "A high P/E often means people expect profits to grow. A low one can mean a bargain, or a business in trouble. It works best when you compare similar companies.",
        ],
        "example": "A stock at $60 that earned $3 a share last year has a P/E of 60 / 3 = 20.",
        "question": "A stock trades at $90 and earned $3 a share last year. What is its P/E?",
        "options": ["270", "87", "30"],
        "answer": 2,
        "why": "90 divided by 3 is 30.",
    },
    {
        "id": "diversify",
        "title": "Why one great stock is still a risk",
        "body": [
            "If all your money is in one company, one bad event can sink everything. Spreading money across companies softens that.",
            "Ten tech stocks aren't as spread out as they look, because the same news can hit all of them. Mixing industries matters too.",
        ],
        "example": "You put $1,000 in one stock and it falls 50%: you lose $500. Spread evenly across ten stocks, the same fall in one costs you $50 if the others stay flat.",
        "question": "Which portfolio is spread out the most?",
        "options": ["Ten chip companies", "One company you know very well", "Five companies in five different industries"],
        "answer": 2,
        "why": "Chip companies tend to move together. Different industries react to different news.",
    },
    {
        "id": "beta",
        "title": "Beta: how bumpy the ride is",
        "body": [
            "Beta compares a stock's swings with the overall market. A beta of 1 has tended to move with the market. A beta of 1.5 has tended to move about one and a half times as much, up and down.",
            "Beta describes the past, and it doesn't measure every kind of risk.",
        ],
        "example": "If the market falls 10%, a stock with a beta of 1.5 would be expected to fall about 15%, though the real move can be very different.",
        "question": "The market rises 4%. Based only on beta, about what move would you expect from a stock with a beta of 0.5?",
        "options": ["Up 2%", "Up 8%", "Down 2%"],
        "answer": 0,
        "why": "4% times 0.5 is 2%, in the same direction as the market.",
    },
    {
        "id": "average",
        "title": "Average cost and real profit",
        "body": [
            "When you buy the same stock at different prices, your average cost is the total you paid divided by the shares you own.",
            "A gain is unrealized while you still hold the stock. It becomes realized when you sell.",
        ],
        "example": "Buy 10 shares at $100 and 10 more at $120. You paid $2,200 for 20 shares, so your average cost is $110.",
        "question": "You buy 1 share at $50 and 3 shares at $70. What is your average cost?",
        "options": ["60 dollars", "65 dollars", "70 dollars"],
        "answer": 1,
        "why": "You paid 50 + 210 = 260 dollars for 4 shares, which is 65 each. The bigger purchase counts more.",
    },
    {
        "id": "headlines",
        "title": "Reading a headline without panicking",
        "body": [
            "News is often reflected in the price within minutes. By the time you read a headline, many investors already have.",
            "MarketMind labels headlines positive or negative by scoring their words. It doesn't understand the story, so it can miss sarcasm, context or what investors expected.",
        ],
        "example": "\"Profit jumps 20%\" sounds great. If investors expected 30%, the stock can still fall.",
        "question": "A company reports record profit and its stock drops. What is a reasonable explanation?",
        "options": ["The price must be a mistake", "Investors expected even more", "Record profit is bad for a company"],
        "answer": 1,
        "why": "Prices move on results compared with expectations, not on results alone.",
    },
]


def is_correct(lesson: dict, choice: str | None) -> bool:
    return choice == lesson["options"][lesson["answer"]]


def earned_badges(completed: set[str], trades: list[dict], rows: list[dict]) -> list[dict]:
    """Badges come from what the account has done, so none are stored."""
    sectors = {r["sector"] for r in rows if r["sector"] != "Other"}
    done = len(completed & {lesson["id"] for lesson in LESSONS})
    return [
        {"icon": "📘", "name": "First lesson", "how": "Pass one quiz", "earned": done >= 1},
        {"icon": "🎓", "name": "All lessons", "how": f"Pass all {len(LESSONS)} quizzes", "earned": done == len(LESSONS)},
        {"icon": "💵", "name": "First trade", "how": "Buy any stock", "earned": len(trades) >= 1},
        {"icon": "🧺", "name": "Spread out", "how": "Hold three sectors at once", "earned": len(sectors) >= 3},
    ]
