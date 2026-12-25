"""Rules, text and lessons. No network."""
import pandas as pd
import pytest
import requests

import ai
import data
import lessons
import llm
import utils

STRONG = {"longName": "Good Co", "revenueGrowth": 0.25, "profitMargins": 0.30, "trailingPE": 14,
          "recommendationKey": "buy", "marketCap": 2e12, "debtToEquity": 30, "freeCashflow": 5e9}
WEAK = {"longName": "Bad Co", "revenueGrowth": -0.30, "profitMargins": -0.40, "trailingPE": None,
        "debtToEquity": 220, "freeCashflow": -1e9}


def test_score_equals_the_points_it_shows():
    for info in (STRONG, WEAK):
        result = ai.generate_score(info)
        expected = 50 + sum(p["points"] for p in result["parts"])
        assert result["score"] == max(0, min(100, expected))
    assert ai.generate_score(STRONG)["label"] == "Strong"
    assert ai.generate_score(WEAK)["label"] == "Weak"


def test_funds_are_not_scored():
    assert ai.generate_score({"trailingPE": 25})["score"] is None


def test_missing_figures_are_not_rated():
    assert set(ai.generate_financial_health({}).values()) == {None}


def test_bull_and_bear_points_follow_the_numbers():
    good, bad = ai.generate_investment_thesis(STRONG), ai.generate_investment_thesis(WEAK)
    assert any("25.0%" in p for p in good["bull"]) and good["bear"] == []
    assert any("30.0%" in p for p in bad["bear"]) and bad["bull"] == []


def test_first_sentence_keeps_company_abbreviations():
    text = "Apple Inc. designs phones. It also sells services."
    assert ai.first_sentence(text) == "Apple Inc. designs phones."


@pytest.mark.parametrize("raw, clean", [
    (" aapl ", "AAPL"), ("$tsla", "TSLA"), ("brk.b", "BRK-B"), ("^GSPC", "^GSPC"),
    ("7203.T", "7203.T"), ("VOD.L", "VOD.L"), ("Apple stock", None), ("<b>", None), ("", None), (None, None),
])
def test_clean_ticker(raw, clean):
    assert utils.clean_ticker(raw) == clean


def test_outside_text_cannot_inject_html():
    assert "<" not in utils.esc("<script>")
    assert utils.safe_link("javascript:alert(1)") == "#"


def test_batched_quotes_skip_tickers_without_two_closes():
    columns = pd.MultiIndex.from_product([["AAA", "BBB"], ["Close", "Volume"]])
    frame = pd.DataFrame([[100, 5, None, None], [110, 7, 50, 1]], columns=columns, dtype=float)
    quotes = data._quotes_from_download(frame, ["AAA", "BBB", "CCC"])
    assert list(quotes) == ["AAA"]
    assert quotes["AAA"]["pct_change"] == pytest.approx(0.10)
    assert quotes["AAA"]["volume"] == 7


def test_every_lesson_has_one_right_answer():
    for lesson in lessons.LESSONS:
        assert [lessons.is_correct(lesson, o) for o in lesson["options"]].count(True) == 1
        assert not lessons.is_correct(lesson, None)
    assert len({lesson["id"] for lesson in lessons.LESSONS}) == len(lessons.LESSONS)


def test_badges_need_real_activity():
    assert not any(b["earned"] for b in lessons.earned_badges(set(), [], []))
    rows = [{"sector": s} for s in ("Energy", "Technology", "Healthcare")]
    everything = lessons.earned_badges({x["id"] for x in lessons.LESSONS}, [{}], rows)
    assert all(b["earned"] for b in everything)


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self.text}}]}


FACTS = "Market cap: $2.00T\nRevenue growth from a year earlier: +25.0%"


def test_ai_summary_with_supported_numbers_is_shown():
    text = "Revenue grew 25% and it is worth $2.00T."
    assert llm.write_summary(FACTS, "key", post=lambda *a, **k: FakeResponse(text)) == text


def test_ai_summary_with_invented_number_is_discarded():
    with pytest.raises(llm.SummaryError):
        llm.write_summary(FACTS, "key", post=lambda *a, **k: FakeResponse("Revenue grew 31%."))


def test_ai_service_failure_is_handled():
    def broken(*args, **kwargs):
        raise requests.ConnectionError()
    with pytest.raises(llm.SummaryError):
        llm.write_summary(FACTS, "key", post=broken)


def test_ai_question_sends_facts_and_question():
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(kwargs["json"])
        return FakeResponse("Revenue grew 25%.")

    assert llm.answer_question("Is it growing?", FACTS, "key", post=fake_post) == "Revenue grew 25%."
    assert "Question: Is it growing?" in sent["messages"][1]["content"]


def test_ai_answer_cannot_borrow_a_number_from_the_question():
    with pytest.raises(llm.SummaryError):
        llm.answer_question("Will it reach 900?", FACTS, "key", post=lambda *a, **k: FakeResponse("Yes, 900."))


def test_blank_ai_question_is_rejected():
    with pytest.raises(llm.SummaryError):
        llm.answer_question("   ", FACTS, "key")
