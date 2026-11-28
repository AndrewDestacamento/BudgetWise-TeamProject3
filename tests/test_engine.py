"""The money engine: every number on screen comes from here."""
from bw import db, engine, ledger, sample


def test_new_goal_starting_amount_is_not_pace():
    ledger.create_goal("Trip", 1000, "2027-02-25", saved=50)
    g = engine.goal_status()
    assert g["saved"] == 50 and g["state"] == "not_started" and g["pace"]["per_day"] == 0
    assert engine.week_summary()["added_to_fund"] == 0


def test_options_reach_the_goal():
    ledger.create_goal("Trip", 1000, "2027-02-25", saved=0)
    g = engine.goal_status()
    for o in g["options"]:
        if o["amount"]:
            # paying this amount every N days until the deadline covers what is left
            payments = g["days_left"] / o["every_days"]
            assert o["amount"] * payments >= g["remaining"] - 0.01


def test_no_deadline_options():
    ledger.create_goal("Laptop", 600, None)
    labels = [o["finish"] for o in engine.goal_status()["options"]]
    assert len(labels) == 3


def test_pace_forecast_and_afford():
    gid = ledger.create_goal("Trip", 1000, "2027-06-01")
    ledger.move_fund(gid, 70, "2026-11-20")
    g = engine.goal_status()
    assert g["pace"]["per_day"] == 10.0            # $70 over a 7-day minimum window
    assert g["forecast"] == "2027-02-27"           # 930 left / $10 a day = 93 days
    a = engine.can_afford(60)
    assert a["days_later"] == 6 and "6 days" in a["text"]


def test_withdrawal_reduces_saved():
    gid = ledger.create_goal("Trip", 1000, None)
    ledger.move_fund(gid, 100, "2026-11-25")
    ledger.move_fund(gid, -30, "2026-11-26")
    assert engine.goal_status()["saved"] == 70


def test_sample_is_gig_worker_and_has_insights():
    sample.load()
    assert engine.income_profile()["pattern"] == "irregular"
    ids = [i["id"] for i in engine.insights()]
    assert "goal_behind" in ids and any(i.startswith("top_") for i in ids)
    w = engine.what_if("dining", 25)
    assert w["per_week"] > 0 and w["days_sooner"] > 0


def test_starting_amount_counts_in_saved_not_week():
    sample.load()
    g = engine.goal_status()
    assert g["saved"] == sum(r["amount"] for r in db.q("SELECT amount FROM fund"))


def test_few_days_gives_no_weekly_patterns():
    ledger.create_goal("Trip", 1000, None)
    ledger.add_spending([{"amount": 20, "category": "dining", "date": "2026-11-25"},
                         {"amount": 4, "category": "dining", "date": "2026-11-26"}])
    ids = [i["id"] for i in engine.insights()]
    assert "early" in ids and not any(i.startswith("top_") for i in ids)
    assert engine.spending_profile()["enough"] is False


def test_other_is_never_the_top_category():
    ledger.create_goal("Trip", 1000, None)
    for d in range(1, 15):
        ledger.add_spending([{"amount": 50, "category": "other", "date": f"2026-11-{d:02d}"},
                             {"amount": 5, "category": "dining", "date": f"2026-11-{d:02d}"}])
    assert engine.spending_profile()["top_flexible"] == "dining"


def test_past_deadline_still_has_options():
    gid = ledger.create_goal("Trip", 1000, "2026-12-01")
    db.x("UPDATE goals SET deadline='2026-11-20' WHERE id=?", (gid,))
    g = engine.goal_status()
    assert g["state"] in ("past_deadline", "not_started") and len(g["options"]) == 3


def test_new_card_statement_is_not_a_spending_jump():
    from pathlib import Path
    S = Path(__file__).resolve().parent.parent / "samples"
    ledger.import_csv((S / "sample_bank_checking.csv").read_bytes(), "bank", "b.csv")
    ledger.import_csv((S / "sample_credit_card.csv").read_bytes(), "card", "c.csv")
    assert "vs_last_month" not in [i["id"] for i in engine.insights()]


def test_restaurant_pos_is_dining():
    from bw.categories import rule_category
    assert rule_category("TST* HOPS N GRAIN", -27.38) == "dining"
