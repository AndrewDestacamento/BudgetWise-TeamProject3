"""AI safety nets, with a fake model (no network)."""
import asyncio
import json

import pytest

from bw import ai


@pytest.fixture
def fake(monkeypatch):
    replies = []
    monkeypatch.setattr(ai, "available", lambda: True)

    async def run(name, instructions, prompt, temperature=0.3):
        return replies.pop(0)
    monkeypatch.setattr(ai, "_run", run)
    return replies


FACTS = {"goal": {"name": "Emergency fund", "remaining": 780.0}, "x": 25.14}
FOCUS = {"id": "top_dining", "title": "Dining is your biggest flexible spending", "detail": "$430.94 in 30 days.",
         "idea": {"days_sooner": 58}}


def test_grounded_advice_is_used(fake):
    fake.append(json.dumps({"title": "Small cut, big help", "message": "Cutting food by $25.14 helps your Emergency fund."}))
    out = asyncio.run(ai.daily_advice(FACTS, FOCUS))
    assert out["source"] == "ai" and "$25.14" in out["message"]


def test_made_up_amount_falls_back(fake):
    bad = json.dumps({"title": "Save", "message": "Save $99.99 a week."})
    fake.extend([bad, bad])
    out = asyncio.run(ai.daily_advice(FACTS, FOCUS))
    assert out["source"] == "calculated" and "$99.99" not in out["message"]


def test_trailing_question_removed(fake):
    fake.append(json.dumps({"title": "Nice", "message": "Skip one takeout today. Want more tips?"}))
    out = asyncio.run(ai.daily_advice(FACTS, FOCUS))
    assert out["message"] == "Skip one takeout today."


def test_chat_retry_then_fail_message(fake):
    fake.extend(["You should save $123.45.", "Still $123.45."])
    out = asyncio.run(ai.answer("how do I save?", FACTS, []))
    assert out["source"] == "failed" and "$123.45" not in out["text"]


def test_chat_guardrail_blocks_before_model(fake):
    out = asyncio.run(ai.answer("should I buy bitcoin?", FACTS, []))
    assert out["source"] == "guardrail" and not fake or out["source"] == "guardrail"


def test_review_fallback_without_ai():
    findings = [{"id": "total", "title": "$90.00 spent in November", "detail": "Across 3 purchases."},
                {"id": "top_everyday", "title": "Dining was the biggest", "detail": "$90.00."}]
    out = asyncio.run(ai.review(findings, FACTS))
    assert out["source"] == "calculated"
    assert out["summary"] == "$90.00 spent in November. Across 3 purchases."
    assert out["points"] == ["Dining was the biggest. $90.00."]


def test_amounts_always_show_cents(fake):
    from bw import engine, ledger
    gid = ledger.create_goal("Trip", 500, "2027-02-27")
    ledger.move_fund(gid, 5.5, "2026-11-26")
    facts = engine.facts_for_ai()
    assert facts["goal"]["saved"] == "$5.50" and facts["goal"]["still_to_go"] == "$494.50"
    fake.append("You have $5.5 saved, $494.5 to go, 1 % of the way.")
    out = asyncio.run(ai.answer("how am I doing?", facts, []))
    assert out["source"] == "ai"
    assert "$5.50" in out["text"] and "$494.50" in out["text"] and "1%" in out["text"]
