"""The money engine: every number BudgetWise shows comes from here. Plain Python, no AI.

The AI layer gets a fact sheet built from these functions and is only allowed to explain it.
Nothing here guesses: if there is not enough data for a number, the number is None and the
screen says so.
"""

from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta

from . import db
from .categories import CATEGORIES, label, merchant_key, pretty_merchant

NOT_SPENDING = {"transfer", "income"}
FLEX_EXCLUDE = {"housing", "utilities", "insurance", "debt_payment", "education", "transfer", "income"}


def r2(v: float) -> float:
    return round(float(v) + 0.0, 2)


def up(v: float) -> float:
    """Round UP to the cent so a suggested amount always reaches the goal."""
    return math.ceil(round(v * 100, 6)) / 100


def money(v: float | None) -> str:
    if v is None:
        return "—"
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.2f}"


def nice(d: date | str | None) -> str | None:
    if d is None:
        return None
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return d.strftime("%a, %b ") + str(d.day) + (d.strftime(", %Y") if d.year != db.today().year else "")


# ------------------------------------------------------------------ goal
def active_goal() -> dict | None:
    g = db.one("SELECT * FROM goals WHERE status='active' ORDER BY created DESC LIMIT 1")
    if not g:
        return None
    g["saved"] = r2(db.one("SELECT COALESCE(SUM(amount),0) s FROM fund WHERE goal_id=?", (g["id"],))["s"])
    return g


def fund_pace(goal: dict, today: date) -> dict:
    """How fast money is going into the fund, measured from real deposits.

    Window: the last 28 days, or since the goal started if that is shorter, but never less
    than 7 days (so one deposit on day one does not look like a huge daily pace).
    """
    started = date.fromisoformat(goal["created"][:10])
    days = max(7, min(28, (today - started).days + 1))
    since = today - timedelta(days=days - 1)
    # The starting amount is money saved before the goal existed, so it is not part of the pace.
    rows = db.q("SELECT amount, date FROM fund WHERE goal_id=? AND date>=? AND date<=? "
                "AND COALESCE(note,'')!='Starting amount'", (goal["id"], since.isoformat(), today.isoformat()))
    added = sum(r["amount"] for r in rows)
    deposits = [r for r in rows if r["amount"] > 0]
    per_day = added / days if added > 0 else 0.0
    return {"window_days": days, "added": r2(added), "deposits": len(deposits),
            "per_day": r2(per_day), "per_week": r2(per_day * 7)}


def _finish_date(remaining: float, per_day: float, today: date) -> date | None:
    if remaining <= 0:
        return today
    if per_day <= 0:
        return None
    return today + timedelta(days=math.ceil(remaining / per_day))


def goal_status(today: date | None = None) -> dict | None:
    today = today or db.today()
    g = active_goal()
    if not g:
        return None
    target, saved = g["target"], g["saved"]
    remaining = r2(max(0.0, target - saved))
    pct = 0 if target <= 0 else min(100, round(saved / target * 100))
    deadline = date.fromisoformat(g["deadline"]) if g["deadline"] else None
    days_left = (deadline - today).days if deadline else None
    pace = fund_pace(g, today)
    forecast = _finish_date(remaining, pace["per_day"], today)

    if remaining <= 0:
        state = "done"
    elif pace["deposits"] == 0:
        state = "not_started"
    elif deadline and days_left is not None and days_left < 0:
        state = "past_deadline"
    elif deadline and forecast and forecast > deadline:
        state = "behind"
    elif deadline:
        state = "on_track"
    else:
        state = "moving"

    out = {
        "id": g["id"], "name": g["name"], "why": g["why"], "target": r2(target), "saved": saved,
        "remaining": remaining, "percent": pct, "deadline": g["deadline"], "deadline_text": nice(deadline),
        "days_left": days_left, "pace": pace, "forecast": forecast.isoformat() if forecast else None,
        "forecast_text": nice(forecast), "state": state, "created": g["created"][:10],
    }
    out["options"] = options(out, today)
    out["boost"] = boost(out, today)
    return out


def _option(text_amount: float, every: int, label_: str, finish: date, today: date) -> dict:
    return {"amount": text_amount, "every_days": every, "label": label_,
            "finish": finish.isoformat(), "finish_text": nice(finish)}


def options(gs: dict, today: date) -> list[dict]:
    """Ways to reach the goal, as plain amounts. Suggestions only: the user adds whatever they want."""
    remaining = gs["remaining"]
    if remaining <= 0:
        return []
    out = []
    if gs["deadline"] and gs["days_left"] is not None and gs["days_left"] > 0:
        days = gs["days_left"]
        finish = date.fromisoformat(gs["deadline"])
        per_day = up(remaining / days)
        out.append(_option(per_day, 1, "a day", finish, today))
        if days >= 6:
            out.append(_option(up(remaining / days * 3), 3, "every 3 days", finish, today))
        if days >= 14:
            out.append(_option(up(remaining / days * 7), 7, "a week", finish, today))
    else:
        for months in (1, 3, 6):
            days = months * 30
            finish = today + timedelta(days=days)
            weekly = up(remaining / days * 7)
            if weekly >= 1:
                out.append(_option(weekly, 7, "a week", finish, today))
    share = income_share_option(remaining, gs["deadline"], today)
    if share:
        out.append(share)
    return out


def income_share_option(remaining: float, deadline: str | None, today: date) -> dict | None:
    """For people paid on no schedule: 'put X% of whatever you earn into the fund'."""
    inc = income_profile(today)
    if not inc["per_week"] or inc["entries"] < 2:
        return None
    days = (date.fromisoformat(deadline) - today).days if deadline else 90
    if days <= 0:
        return None
    expected = inc["per_week"] / 7 * days
    pct = math.ceil(remaining / expected * 100 / 5) * 5 if expected > 0 else None
    if not pct or pct > 60:
        return None
    finish = today + timedelta(days=days)
    return {"amount": None, "percent": pct, "every_days": None, "label": "of every payment you get",
            "finish": finish.isoformat(), "finish_text": nice(finish)}


def boost(gs: dict, today: date) -> dict | None:
    """'Add $5 more a week and you finish N days sooner.' Based on the real pace."""
    if gs["remaining"] <= 0 or gs["pace"]["per_day"] <= 0:
        return None
    per_day = gs["pace"]["per_day"]
    base = _finish_date(gs["remaining"], per_day, today)
    for extra in (5, 10, 20, 50):
        faster = _finish_date(gs["remaining"], per_day + extra / 7, today)
        saved_days = (base - faster).days
        if saved_days >= 3:
            return {"extra_per_week": float(extra), "days_sooner": saved_days,
                    "new_finish": faster.isoformat(), "new_finish_text": nice(faster)}
    return None


# ------------------------------------------------------------------ spending profile
def _spending(since: date, until: date) -> list[dict]:
    return db.q("SELECT * FROM spending WHERE date>=? AND date<=? AND category NOT IN ('transfer','income')",
                (since.isoformat(), until.isoformat()))


def data_window(today: date, days: int = 30) -> tuple[date, date, bool]:
    """The 30 days we describe. If the newest data is older than a few days (a CSV exported
    a while ago), describe the 30 days ending at the newest entry instead of empty days."""
    last = db.one("SELECT MAX(date) d FROM spending WHERE category NOT IN ('transfer','income')")
    end = today
    shifted = False
    if last and last["d"]:
        newest = date.fromisoformat(last["d"])
        if newest < today - timedelta(days=4) and not db.one(
                "SELECT 1 FROM spending WHERE source='manual' AND date>=?", ((today - timedelta(days=7)).isoformat(),)):
            end, shifted = newest, True
    return end - timedelta(days=days - 1), end, shifted


def spending_profile(today: date | None = None) -> dict:
    today = today or db.today()
    start, end, shifted = data_window(today)
    rows = _spending(start, end)
    first_any = db.one("SELECT MIN(date) d FROM spending WHERE category NOT IN ('transfer','income')")["d"]
    covered_from = max(start, date.fromisoformat(first_any)) if first_any else start
    days = max(1, (end - covered_from).days + 1)

    by_cat = defaultdict(float)
    for r in rows:
        by_cat[r["category"]] += r["amount"]
    total = sum(by_cat.values())
    flex = {c: v for c, v in by_cat.items() if c not in FLEX_EXCLUDE}
    flex_total = sum(flex.values())
    cats = [{"id": c, "label": label(c), "amount": r2(v), "share": round(v / total * 100) if total else 0,
             "flexible": c not in FLEX_EXCLUDE}
            for c, v in sorted(by_cat.items(), key=lambda kv: -kv[1])]

    weekend, weekday = defaultdict(float), defaultdict(float)
    for r in rows:
        if r["category"] in FLEX_EXCLUDE:
            continue
        d = date.fromisoformat(r["date"])
        (weekend if d.weekday() >= 5 else weekday)[d] += r["amount"]
    n_weekend = sum(1 for i in range(days) if (covered_from + timedelta(days=i)).weekday() >= 5)
    n_weekday = days - n_weekend
    weekend_avg = r2(sum(weekend.values()) / n_weekend) if n_weekend else None
    weekday_avg = r2(sum(weekday.values()) / n_weekday) if n_weekday else None

    merchants = defaultdict(lambda: {"amount": 0.0, "count": 0, "category": None})
    for r in rows:
        name = r["merchant"] or (r["note"] or label(r["category"]))
        key = merchant_key(name) if r["merchant"] else name.strip().title()
        m = merchants[key]
        m["amount"] += r["amount"]
        m["count"] += 1
        m["category"] = r["category"]
        m["name"] = pretty_merchant(r["merchant"]) if r["merchant"] else name.strip().title()
    top_merchants = sorted(({"name": m["name"], "amount": r2(m["amount"]), "count": m["count"],
                             "category": m["category"]} for m in merchants.values()),
                           key=lambda m: -m["amount"])[:8]

    by_day = defaultdict(float)
    for r in rows:
        if r["category"] not in FLEX_EXCLUDE:
            by_day[r["date"]] += r["amount"]
    daily = [{"date": (covered_from + timedelta(days=i)).isoformat(),
              "amount": r2(by_day.get((covered_from + timedelta(days=i)).isoformat(), 0.0))}
             for i in range(days)]

    prev_start = start - timedelta(days=30)
    prev_rows = _spending(prev_start, start - timedelta(days=1))
    prev_flex = sum(r["amount"] for r in prev_rows if r["category"] not in FLEX_EXCLUDE)
    prev_days = len({r["date"] for r in prev_rows})
    # Only compare if every way of paying (bank, card) has data for the earlier 30 days too.
    # Otherwise a card statement that starts this month looks like a spending jump.
    for pay in {r["payment"] for r in rows}:
        first = db.one("SELECT MIN(date) d FROM spending WHERE payment=? AND category NOT IN ('transfer','income')", (pay,))["d"]
        if first and date.fromisoformat(first) > prev_start + timedelta(days=3):
            prev_days = 0

    flex_ranked = {c: v for c, v in flex.items() if c != "other"}
    return {
        "start": covered_from.isoformat(), "end": end.isoformat(), "days": days, "shifted": shifted,
        "enough": days >= 7,   # fewer than 7 days can't show a real week
        "range_text": f"{nice(covered_from)} – {nice(end)}",
        "entries": len(rows), "total": r2(total), "flexible_total": r2(flex_total),
        "flexible_per_day": r2(flex_total / days) if rows else None,
        "flexible_per_week": r2(flex_total / days * 7) if rows else None,
        "categories": cats,
        "top_flexible": max(flex_ranked, key=flex_ranked.get) if flex_ranked else None,
        "weekend_per_day": weekend_avg, "weekday_per_day": weekday_avg,
        "merchants": top_merchants, "daily": daily,
        "previous_flexible_total": r2(prev_flex) if prev_days >= 14 else None,
        "subscriptions": recurring(today),
        "card_payments": r2(sum(r["amount"] for r in db.q(
            "SELECT amount FROM spending WHERE category='transfer' AND note='Credit card payment' AND date>=? AND date<=?",
            (start.isoformat(), end.isoformat())))),
        "has_card_import": bool(db.one("SELECT 1 FROM imports WHERE kind='card'")),
    }


def recurring(today: date) -> list[dict]:
    """Charges that repeat: same merchant, similar amount, in 2+ different months, or a known
    subscription service."""
    rows = db.q("SELECT * FROM spending WHERE date>=? AND category NOT IN ('transfer','income')",
                ((today - timedelta(days=100)).isoformat(),))
    groups = defaultdict(list)
    for r in rows:
        if r["merchant"]:
            groups[merchant_key(r["merchant"])].append(r)
    out = []
    for key, items in groups.items():
        months = {i["date"][:7] for i in items}
        amounts = [i["amount"] for i in items]
        steady = max(amounts) <= min(amounts) * 1.15 + 0.5
        is_sub = items[0]["category"] in ("subscriptions",)
        if (len(months) >= 2 and steady and len(items) <= len(months) + 1) or (is_sub and steady):
            out.append({"name": pretty_merchant(items[-1]["merchant"]), "amount": r2(amounts[-1]),
                        "category": items[0]["category"], "last": max(i["date"] for i in items)})
    return sorted(out, key=lambda s: -s["amount"])


def income_profile(today: date | None = None) -> dict:
    """What money comes in, and how steady it is. Works for paychecks and for gigs."""
    today = today or db.today()
    rows = db.q("SELECT * FROM income WHERE date>=? AND date<=? ORDER BY date",
                ((today - timedelta(days=83)).isoformat(), today.isoformat()))
    if not rows:
        return {"entries": 0, "per_week": None, "slowest_week": None, "best_week": None, "pattern": "unknown",
                "typical_payment": None,
                "last_date": None, "days_since_last": None, "weeks": []}
    first = date.fromisoformat(rows[0]["date"])
    n_weeks = max(1, min(12, math.ceil(((today - first).days + 1) / 7)))
    weeks = [0.0] * n_weeks
    for r in rows:
        i = (today - date.fromisoformat(r["date"])).days // 7
        if i < n_weeks:
            weeks[i] += r["amount"]
    weeks = list(reversed(weeks))
    dates = sorted({date.fromisoformat(r["date"]) for r in rows})
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    pattern = "unknown"
    if len(gaps) >= 2:
        mean = statistics.mean(gaps)
        spread = statistics.pstdev(gaps)
        amounts = [r["amount"] for r in rows]
        amount_spread = statistics.pstdev(amounts) / statistics.mean(amounts) if statistics.mean(amounts) else 0
        pattern = "regular" if spread <= 2 and mean >= 5 and amount_spread < 0.25 else "irregular"
        if pattern == "regular":
            pattern = "weekly" if mean < 9 else "every_2_weeks" if mean < 18 else "monthly"
    full_weeks = weeks[:-1] if len(weeks) > 1 else weeks   # the current week is not over yet
    last = dates[-1]
    return {
        "entries": len(rows), "total": r2(sum(r["amount"] for r in rows)),
        "per_week": r2(sum(weeks) / n_weeks), "slowest_week": r2(min(full_weeks)), "best_week": r2(max(full_weeks)),
        "pattern": pattern, "typical_payment": r2(statistics.median(r["amount"] for r in rows)),
        "last_date": last.isoformat(), "days_since_last": (today - last).days,
        "weeks": [r2(w) for w in weeks],
    }


# ------------------------------------------------------------------ insights (facts the code found)
def _goal_days_for(amount_per_week: float, gs: dict | None, today: date) -> int | None:
    """How many days sooner the goal is reached if this much more goes in each week."""
    if not gs or gs["remaining"] <= 0 or amount_per_week <= 0:
        return None
    per_day = gs["pace"]["per_day"]
    if per_day <= 0:
        return None
    a = _finish_date(gs["remaining"], per_day, today)
    b = _finish_date(gs["remaining"], per_day + amount_per_week / 7, today)
    return (a - b).days if a and b else None


def insights(today: date | None = None) -> list[dict]:
    today = today or db.today()
    sp = spending_profile(today)
    inc = income_profile(today)
    gs = goal_status(today)
    out = []

    def add(id_, severity, icon, title, detail, numbers, idea=None):
        out.append({"id": id_, "severity": severity, "icon": icon, "title": title, "detail": detail,
                    "numbers": numbers, "idea": idea})

    if gs:
        if gs["state"] == "done":
            add("goal_done", "good", "check", f"You reached {gs['name']}!",
                f"You saved {money(gs['saved'])}. When you're ready, start your next goal on the You page.",
                {"saved": gs["saved"]})
        elif gs["state"] == "behind":
            need = next((o for o in gs["options"] if o["every_days"] == 7), gs["options"][0] if gs["options"] else None)
            add("goal_behind", "high", "target", f"{gs['name']} is behind schedule",
                f"At your current pace you'd finish {gs['forecast_text']}, after your date ({gs['deadline_text']}).",
                {"forecast": gs["forecast_text"], "deadline": gs["deadline_text"],
                 "needed": need["amount"] if need else None, "needed_every": need["label"] if need else None})
        elif gs["state"] == "on_track":
            add("goal_on_track", "good", "check", f"{gs['name']} is on track",
                f"At your pace you'll reach {money(gs['target'])} around {gs['forecast_text']}.",
                {"forecast": gs["forecast_text"], "target": gs["target"]})
        elif gs["state"] == "not_started":
            add("goal_start", "medium", "target", "Make your first deposit",
                f"Your fund has {money(gs['saved'])}. Any amount counts, even {money(5.0)}.",
                {"saved": gs["saved"]})

    if sp["entries"] and not sp["enough"]:
        add("early", "low", "receipt", "Keep logging for a few more days",
            f"You have {sp['days']} day{'s' if sp['days'] != 1 else ''} of spending so far. After a week, "
            "BudgetWise can show your real patterns. Uploading a bank statement does it right away.",
            {"days": sp["days"]})
    if sp["entries"] and sp["enough"] and sp["top_flexible"]:
        c = sp["top_flexible"]
        amt = next(x["amount"] for x in sp["categories"] if x["id"] == c)
        weekly_cut = r2(amt / sp["days"] * 7 * 0.25)
        sooner = _goal_days_for(weekly_cut, gs, today)
        add(f"top_{c}", "medium", "trending-up", f"{label(c)} is your biggest flexible spending",
            f"{money(amt)} in {sp['days']} days. Cutting it by a quarter frees about {money(weekly_cut)} a week.",
            {"category": label(c), "amount": amt, "days": sp["days"], "weekly_cut": weekly_cut,
             "days_sooner": sooner},
            {"type": "cut", "category": c, "percent": 25, "per_week": weekly_cut, "days_sooner": sooner})

    if sp["enough"] and sp["weekend_per_day"] and sp["weekday_per_day"] and sp["weekend_per_day"] > sp["weekday_per_day"] * 1.5 \
            and sp["weekend_per_day"] - sp["weekday_per_day"] >= 8:
        add("weekends", "medium", "calendar", "Weekends cost you more",
            f"You spend about {money(sp['weekend_per_day'])} a day on weekends vs {money(sp['weekday_per_day'])} on weekdays.",
            {"weekend": sp["weekend_per_day"], "weekday": sp["weekday_per_day"]})

    frequent = [m for m in sp["merchants"] if sp["enough"] and m["count"] >= 5 and m["category"] in ("dining", "shopping", "entertainment")]
    if frequent:
        m = max(frequent, key=lambda m: m["count"])
        add("habit_" + m["name"].lower().replace(" ", "_"), "medium", "repeat", f"{m['count']} visits to {m['name']}",
            f"That added up to {money(m['amount'])} in {sp['days']} days.",
            {"merchant": m["name"], "count": m["count"], "amount": m["amount"]})

    subs = sp["subscriptions"]
    if subs:
        tot = r2(sum(s["amount"] for s in subs))
        add("subscriptions", "low", "repeat", f"{len(subs)} repeating charge{'s' if len(subs) != 1 else ''}",
            f"About {money(tot)} a month: " + ", ".join(f"{s['name']} {money(s['amount'])}" for s in subs[:4]) + ".",
            {"monthly": tot, "items": [{"name": s["name"], "amount": s["amount"]} for s in subs[:4]]})

    if sp["previous_flexible_total"]:
        prev, cur = sp["previous_flexible_total"], sp["flexible_total"]
        change = r2(cur - prev)
        if abs(change) >= max(25, prev * 0.15):
            better = change < 0
            add("vs_last_month", "good" if better else "medium", "trending-up",
                f"Flexible spending is {'down' if better else 'up'} {money(abs(change))}",
                f"{money(cur)} in the last 30 days vs {money(prev)} the 30 days before.",
                {"current": cur, "previous": prev, "change": abs(change)})

    fees = next((x for x in sp["categories"] if x["id"] == "fees"), None)
    if fees:
        add("fees", "high", "alert", f"{money(fees['amount'])} in bank fees",
            "Fees are money that buys nothing. Ask your bank about alerts to avoid them.", {"amount": fees["amount"]})

    if sp["card_payments"] and not sp["has_card_import"]:
        add("card_hidden", "low", "card", f"{money(sp['card_payments'])} went to credit card payments",
            "Upload your credit card statement too, so BudgetWise can see what that money was spent on.",
            {"amount": sp["card_payments"]})

    if inc["entries"] >= 3 and inc["pattern"] == "irregular" and inc["slowest_week"] is not None:
        add("income_irregular", "low", "wave", "Your income changes week to week",
            f"Slowest week: {money(inc['slowest_week'])}. Average: {money(inc['per_week'])} a week. "
            "Plan around the slow weeks.", {"slowest": inc["slowest_week"], "average": inc["per_week"]})

    return out


# ------------------------------------------------------------------ what-if and afford
def what_if(category: str, percent: int, today: date | None = None) -> dict:
    today = today or db.today()
    sp = spending_profile(today)
    gs = goal_status(today)
    amt = next((c["amount"] for c in sp["categories"] if c["id"] == category), 0.0)
    per_week = r2(amt / sp["days"] * 7 * percent / 100) if sp["days"] else 0.0
    sooner = _goal_days_for(per_week, gs, today)
    new_finish = None
    if gs and gs["remaining"] > 0:
        per_day = gs["pace"]["per_day"] + per_week / 7
        f = _finish_date(gs["remaining"], per_day, today)
        new_finish = nice(f)
    return {"category": category, "label": label(category), "percent": percent, "per_week": per_week,
            "per_month": r2(per_week * 30 / 7), "days_sooner": sooner, "new_finish_text": new_finish,
            "current_finish_text": gs["forecast_text"] if gs else None}


def can_afford(amount: float, today: date | None = None) -> dict:
    """Not yes/no: what this purchase does to the goal."""
    today = today or db.today()
    gs = goal_status(today)
    sp = spending_profile(today)
    out = {"amount": r2(amount), "goal": gs["name"] if gs else None, "days_later": None,
           "typical_day": sp["flexible_per_day"], "share_of_remaining": None}
    if gs and gs["remaining"] > 0:
        out["share_of_remaining"] = round(amount / gs["remaining"] * 100) if gs["remaining"] else None
        if gs["pace"]["per_day"] > 0:
            out["days_later"] = math.ceil(amount / gs["pace"]["per_day"])
    if gs and gs["remaining"] > 0 and out["days_later"] is not None:
        text = (f"You can, but it's {money(amount)} that won't go to {gs['name']}. "
                f"At your pace, that pushes your goal back about {out['days_later']} day"
                f"{'s' if out['days_later'] != 1 else ''}.")
    elif gs and gs["remaining"] > 0:
        text = (f"That's {out['share_of_remaining']}% of what you still need for {gs['name']} "
                f"({money(gs['remaining'])}). Once you've made a few deposits I can tell you how many days it costs.")
    else:
        text = f"{money(amount)} is about {round(amount / sp['flexible_per_day'], 1)} days of your usual spending." \
            if sp["flexible_per_day"] else f"Log a few days of spending and I can compare {money(amount)} to your usual."
    out["text"] = text
    return out


# ------------------------------------------------------------------ activity and today
def activity(limit: int = 300) -> list[dict]:
    rows = []
    for r in db.q("SELECT * FROM spending ORDER BY date DESC, created DESC LIMIT ?", (limit,)):
        rows.append({"id": r["id"], "kind": "spend", "date": r["date"], "amount": -r["amount"],
                     "title": (pretty_merchant(r["merchant"]) if r["merchant"] else (r["note"] or label(r["category"]))),
                     "category": r["category"], "note": r["note"], "payment": r["payment"], "source": r["source"],
                     "created": r["created"]})
    for r in db.q("SELECT * FROM income ORDER BY date DESC LIMIT ?", (limit,)):
        rows.append({"id": r["id"], "kind": "income", "date": r["date"], "amount": r["amount"],
                     "title": r["note"] or "Money in", "category": "income", "source": r["source"],
                     "created": r["created"]})
    for r in db.q("SELECT f.*, g.name goal FROM fund f JOIN goals g ON g.id=f.goal_id ORDER BY f.date DESC LIMIT ?",
                  (limit,)):
        rows.append({"id": r["id"], "kind": "fund", "date": r["date"], "amount": r["amount"],
                     "title": ("Added to " if r["amount"] > 0 else "Took from ") + r["goal"],
                     "category": "fund", "note": r["note"], "source": "manual", "created": r["created"]})
    rows.sort(key=lambda r: (r["date"], r["created"]), reverse=True)
    return rows[:limit]


def logged_on(d: date) -> bool:
    iso = d.isoformat()
    return any(db.one(f"SELECT 1 FROM {t} WHERE date=? LIMIT 1", (iso,)) for t in ("spending", "income", "fund"))


def week_summary(today: date | None = None) -> dict:
    today = today or db.today()
    start = today - timedelta(days=today.weekday())
    rows = _spending(start, today)
    days = []
    for i in range(7):
        d = start + timedelta(days=i)
        amt = sum(r["amount"] for r in rows if r["date"] == d.isoformat())
        days.append({"date": d.isoformat(), "label": d.strftime("%a"), "amount": r2(amt), "future": d > today})
    fund = db.one("SELECT COALESCE(SUM(amount),0) s FROM fund WHERE date>=? AND date<=? AND COALESCE(note,'')!='Starting amount'",
                  (start.isoformat(), today.isoformat()))["s"]
    return {"start": start.isoformat(), "spent": r2(sum(r["amount"] for r in rows)), "days": days,
            "added_to_fund": r2(fund)}


def quick_buttons() -> list[dict]:
    """The user's most common hand-logged purchases, as one-tap buttons."""
    rows = db.q("SELECT note, category, amount FROM spending WHERE source='manual' AND note IS NOT NULL AND note!='' "
                "ORDER BY created DESC LIMIT 60")
    c = Counter((r["note"].strip().title(), r["category"]) for r in rows)
    out = []
    for (note, cat), n in c.most_common(4):
        last = next(r["amount"] for r in rows if r["note"].strip().title() == note)
        out.append({"note": note, "category": cat, "amount": r2(last)})
    return out


def facts_for_ai(today: date | None = None) -> dict:
    """The compact fact sheet the AI may use. Every amount it writes must come from here."""
    today = today or db.today()
    gs = goal_status(today)
    sp = spending_profile(today)
    inc = income_profile(today)
    wk = week_summary(today)
    # Amounts go to the AI already written the way people read them ($5.50, not 5.5),
    # so the AI copies them that way.
    m = lambda v: money(v) if v is not None else None
    goal = None
    if gs:
        goal = {k: gs[k] for k in ("name", "why", "deadline_text", "days_left", "forecast_text", "state")}
        goal.update({"target": m(gs["target"]), "saved": m(gs["saved"]), "remaining": m(gs["remaining"]),
                     "percent_saved": f"{gs['percent']}%", "pace_per_week": m(gs["pace"]["per_week"])})
        goal["options"] = [(f"{money(o['amount'])} {o['label']}" if o.get("amount") else f"{o['percent']}% {o['label']}")
                           + f" (finish {o['finish_text']})" for o in gs["options"]]
        if gs["boost"]:
            goal["boost"] = (f"{money(gs['boost']['extra_per_week'])} more a week finishes "
                             f"{gs['boost']['days_sooner']} days sooner ({gs['boost']['new_finish_text']})")
    return {
        "today": nice(today),
        "goal": goal,
        "spending_last_30_days": {
            "range": sp["range_text"], "days_of_data": sp["days"], "flexible_total": m(sp["flexible_total"]),
            "per_week": m(sp["flexible_per_week"]), "per_day": m(sp["flexible_per_day"]),
            "top_categories": [{"category": c["label"], "amount": m(c["amount"])} for c in sp["categories"][:5]],
            "top_places": [{"name": x["name"], "visits": x["count"], "amount": m(x["amount"])} for x in sp["merchants"][:5]],
            "weekend_per_day": m(sp["weekend_per_day"]), "weekday_per_day": m(sp["weekday_per_day"]),
            "repeating_charges": [{"name": s["name"], "amount": m(s["amount"])} for s in sp["subscriptions"][:5]],
        } if sp["entries"] else "No spending logged yet.",
        "income": {"pattern": inc["pattern"], "per_week": m(inc["per_week"]), "slowest_week": m(inc["slowest_week"]),
                   "typical_payment": m(inc["typical_payment"]), "days_since_last": inc["days_since_last"]}
        if inc["entries"] else "No income logged yet.",
        "this_week": {"spent": m(wk["spent"]), "added_to_fund": m(wk["added_to_fund"])},
    }
