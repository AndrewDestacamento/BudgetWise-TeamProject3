"""The money engine: every number BudgetWise shows comes from here. Plain Python, no AI.

Every number follows a rule simple enough to check by hand, and the screen shows that rule
under the number. Nothing here forecasts or guesses: if there isn't enough data for a number,
it is left out and the screen says why.

The goal's weeks
  A goal's weeks start on the day it was created: week 1 is that day and the six after it.
  "This week" is the current one of those weeks.

Weekly plan (needs a goal date)
  What was still to go when this week started, spread evenly over the time left:
      to go at the start of this week  ÷  weeks left       (rounded up to the cent)
  So following the plan every week reaches the goal exactly on the date.

On track or behind (needs a goal date)
  Saving evenly from the start date to the goal date, by the end of last week you'd have:
      goal amount × days in finished weeks ÷ days in the whole goal
  If you have at least that, you're on track. If not, the difference is how far behind you are.
  On the first week nobody can be behind, because no week has finished yet.

Spending
  Totals for one calendar month. Bills and everything else count; card payments don't,
  because the purchases on the card are counted already.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import db
from .categories import label, merchant_key, pretty_merchant

NOT_SPENDING = ("transfer", "income")
# Bills you can't simply spend less on this week. Cut suggestions never point at these.
FIXED = {"housing", "utilities", "insurance", "debt_payment", "education", "fees"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


# ------------------------------------------------------------------ small helpers
def r2(v: float) -> float:
    """Round to the cent the way people do by hand: halves go up ($97.275 -> $97.28)."""
    return float(Decimal(repr(round(float(v), 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) + 0.0


def up(v: float) -> float:
    """Round UP to the cent, so following a plan always reaches the goal."""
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


def short(d: date) -> str:
    return d.strftime("%b ") + str(d.day)


def _span(start: date, end: date) -> str:
    return f"{short(start)} – {short(end)}"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


# ------------------------------------------------------------------ goal
def active_goal() -> dict | None:
    g = db.one("SELECT * FROM goals WHERE status='active' ORDER BY created DESC LIMIT 1")
    if not g:
        return None
    g["saved"] = r2(db.one("SELECT COALESCE(SUM(amount),0) s FROM fund WHERE goal_id=?", (g["id"],))["s"])
    return g


def _added_between(goal_id: str, start: date, end: date) -> float:
    """Money put in (minus money taken out) between two days. The starting amount entered at
    setup is money saved before the goal began, so it never counts as 'added this week'."""
    return r2(db.one("SELECT COALESCE(SUM(amount),0) s FROM fund WHERE goal_id=? AND date>=? AND date<=? "
                     "AND COALESCE(note,'')!='Starting amount'", (goal_id, start.isoformat(), end.isoformat()))["s"])


def goal_status(today: date | None = None) -> dict | None:
    today = today or db.today()
    g = active_goal()
    if not g:
        return None
    target, saved = r2(g["target"]), g["saved"]
    to_go = r2(max(0.0, target - saved))
    percent = 100 if saved >= target else max(0, int(saved * 100 // target))
    created = date.fromisoformat(g["created"][:10])
    deadline = date.fromisoformat(g["deadline"]) if g["deadline"] else None

    # the goal's own weeks
    week_index = max(0, (today - created).days) // 7
    week_start = created + timedelta(days=7 * week_index)
    week_end = week_start + timedelta(days=6)
    added = _added_between(g["id"], week_start, week_end)
    total_weeks = math.ceil(max(1, (deadline - created).days) / 7) if deadline else None

    out = {
        "id": g["id"], "name": g["name"], "why": g["why"], "target": target, "saved": saved, "to_go": to_go,
        "percent": percent, "created": created.isoformat(), "deadline": g["deadline"],
        "deadline_text": nice(deadline), "days_left": (deadline - today).days if deadline else None,
        "week": {"number": week_index + 1, "of": total_weeks, "start": week_start.isoformat(),
                 "end": week_end.isoformat(), "dates": _span(week_start, week_end), "added": added,
                 "plan": None, "left": None, "done": False, "math": None},
        "schedule": None,
    }

    if to_go <= 0:
        out["state"] = "done"
        return out
    if not deadline:
        out["state"] = "no_date"
        return out
    if today > deadline:
        out["state"] = "past_deadline"
        return out

    # weekly plan: what was to go when this week started, spread over the time left
    to_go_at_start = r2(max(0.0, target - (saved - added)))
    days_left = max(1, (deadline - week_start).days)
    if days_left <= 7:
        plan = up(to_go_at_start)
        plan_math = f"This is the last week, so it's everything still to go: {money(to_go_at_start)}"
    elif days_left % 7 == 0:
        plan = up(to_go_at_start / (days_left // 7))
        plan_math = f"{money(to_go_at_start)} to go ÷ {days_left // 7} weeks left"
    else:
        plan = up(to_go_at_start * 7 / days_left)
        plan_math = f"{money(to_go_at_start)} to go × 7 days ÷ {days_left} days left"
    left = r2(max(0.0, plan - added))
    out["week"].update({"plan": plan, "left": left, "done": left <= 0,
                        "math": plan_math + (", rounded up to the cent" if not plan_math.startswith("This") else "")})

    # on track: compare with saving evenly, counting only finished weeks
    total_days = max(1, (deadline - created).days)
    finished_days = min(total_days, week_index * 7)
    expected = r2(target * finished_days / total_days)
    behind_by = r2(max(0.0, expected - saved))
    if finished_days == 0:
        sched_math = "No week has finished yet, so you can't be behind."
    else:
        weeks = "1 full week" if week_index == 1 else f"{week_index} full weeks"
        sched_math = f"{money(target)} goal × {finished_days} days ({weeks}) ÷ {total_days} days"
    out["schedule"] = {"expected": expected, "behind_by": behind_by, "finished_weeks": week_index,
                       "math": sched_math}
    out["state"] = "behind" if behind_by > 0 else "on_track"
    return out


# ------------------------------------------------------------------ spending by month
def _month_bounds(month: str) -> tuple[date, date]:
    y, m = map(int, month.split("-"))
    start = date(y, m, 1)
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    return start, nxt - timedelta(days=1)


def month_label(month: str) -> str:
    y, m = map(int, month.split("-"))
    return f"{MONTHS[m - 1]} {y}"


def months_with_data(today: date | None = None) -> list[str]:
    today = today or db.today()
    rows = db.q("SELECT DISTINCT substr(date,1,7) m FROM spending WHERE category NOT IN (?,?) AND date<=? "
                "ORDER BY m DESC", (*NOT_SPENDING, today.isoformat()))
    return [r["m"] for r in rows]


def _spending_rows(start: date, end: date) -> list[dict]:
    return db.q("SELECT * FROM spending WHERE date>=? AND date<=? AND category NOT IN (?,?) ORDER BY date",
                (start.isoformat(), end.isoformat(), *NOT_SPENDING))


def _title(r: dict) -> str:
    return pretty_merchant(r["merchant"]) if r["merchant"] else (r["note"] or label(r["category"])).strip().title()


def month_summary(month: str, today: date | None = None) -> dict:
    today = today or db.today()
    start, last = _month_bounds(month)
    end = min(last, today)
    rows = _spending_rows(start, end)
    is_current = start <= today <= last

    by_cat = defaultdict(float)
    for r in rows:
        by_cat[r["category"]] += r["amount"]
    total = r2(sum(by_cat.values()))
    cats = [{"id": c, "label": label(c), "amount": r2(v), "share": round(v / total * 100) if total else 0,
             "everyday": c not in FIXED}
            for c, v in sorted(by_cat.items(), key=lambda kv: -kv[1])]
    everyday = [c for c in cats if c["everyday"] and c["id"] != "other"]

    by_day = defaultdict(float)
    for r in rows:
        by_day[r["date"]] += r["amount"]
    days = [{"date": (start + timedelta(days=i)).isoformat(), "day": i + 1,
             "amount": r2(by_day.get((start + timedelta(days=i)).isoformat(), 0.0))}
            for i in range((end - start).days + 1)] if end >= start else []

    # Rent is always the biggest purchase, so name the biggest everyday one instead.
    biggest = max((r for r in rows if r["category"] not in FIXED), key=lambda r: r["amount"], default=None)
    places = defaultdict(lambda: {"amount": 0.0, "count": 0})
    for r in rows:
        if r["merchant"]:                       # only real merchant names from a statement
            p = places[merchant_key(r["merchant"])]
            p["name"] = pretty_merchant(r["merchant"])
            p["amount"] += r["amount"]
            p["count"] += 1
    frequent = max(places.values(), key=lambda p: (p["count"], p["amount"]), default=None)
    if frequent and frequent["count"] < 4:
        frequent = None

    # Compare with the month before only when both months are complete and fully covered.
    # A month in progress, or a statement that starts mid-month, would make a false comparison.
    previous = None
    p_start, p_last = _month_bounds(f"{(start - timedelta(days=1)):%Y-%m}")
    first = db.one("SELECT MIN(date) d FROM spending WHERE category NOT IN (?,?)", NOT_SPENDING)["d"]
    if not is_current and first and date.fromisoformat(first) <= p_start:
        p_total = r2(sum(r["amount"] for r in _spending_rows(p_start, p_last)))
        previous = {"month": f"{p_start:%Y-%m}", "label": MONTHS[p_start.month - 1], "total": p_total,
                    "change": r2(total - p_total)}

    card_payments = r2(db.one("SELECT COALESCE(SUM(amount),0) s FROM spending WHERE category='transfer' "
                              "AND note='Credit card payment' AND date>=? AND date<=?",
                              (start.isoformat(), end.isoformat()))["s"])
    income = db.one("SELECT COALESCE(SUM(amount),0) s, COUNT(*) n FROM income WHERE date>=? AND date<=?",
                    (start.isoformat(), end.isoformat()))
    return {
        "month": month, "label": month_label(month), "name": MONTHS[start.month - 1], "is_current": is_current,
        "start": start.isoformat(), "end": end.isoformat(), "range": _span(start, end),
        "total": total, "count": len(rows), "categories": cats,
        "top": cats[0] if cats else None,
        "top_everyday": everyday[0] if everyday else None,
        "biggest": {"title": _title(biggest), "amount": r2(biggest["amount"]), "date": biggest["date"],
                    "date_text": short(date.fromisoformat(biggest["date"]))} if biggest else None,
        "frequent": {"name": frequent["name"], "count": frequent["count"], "amount": r2(frequent["amount"])}
        if frequent else None,
        "previous": previous, "days": days,
        "card_payments": card_payments, "has_card_import": bool(db.one("SELECT 1 FROM imports WHERE kind='card'")),
        "money_in": {"total": r2(income["s"]), "count": income["n"]},
    }


def month_entries(month: str) -> list[dict]:
    start, last = _month_bounds(month)
    return [e for e in activity(2000) if start.isoformat() <= e["date"] <= last.isoformat()]


# ------------------------------------------------------------------ facts the code found
def _fact(id_, kind, title, detail, action=None, numbers=None):
    return {"id": id_, "kind": kind, "title": title, "detail": detail, "action": action, "numbers": numbers or {}}


GOAL_FIRST = ("goal_done", "goal_past", "goal_behind")


def tips(today: date | None = None) -> list[dict]:
    """Short, true statements about the goal and spending, most important first. The daily
    coach message is written about one of these, and only these."""
    today = today or db.today()
    gs = goal_status(today)
    out = []
    if gs:
        name, wk = gs["name"], gs["week"]
        if gs["state"] == "done":
            out.append(_fact("goal_done", "good", f"You reached {name}!",
                             f"You saved {money(gs['saved'])}. When you're ready, start your next goal on the You page.",
                             {"label": "Start a new goal", "to": "/you"}))
        elif gs["state"] == "past_deadline":
            out.append(_fact("goal_past", "high", f"The date for {name} has passed",
                             f"You have {money(gs['saved'])} of {money(gs['target'])}. Pick a new date on the You "
                             f"page to get a fresh weekly plan.", {"label": "Pick a new date", "to": "/you"}))
        elif gs["state"] == "behind":
            s = gs["schedule"]
            out.append(_fact("goal_behind", "high", f"You're {money(s['behind_by'])} behind on {name}",
                             f"By now you'd want {money(s['expected'])} saved. You have {money(gs['saved'])}. "
                             f"Adding {money(s['behind_by'])} catches you up.",
                             {"label": f"Add {money(s['behind_by'])}", "action": "fund", "amount": s["behind_by"]},
                             {"expected": s["expected"], "saved": gs["saved"], "behind_by": s["behind_by"]}))
        if gs["state"] in ("on_track", "behind") and wk["plan"]:
            if wk["done"]:
                out.append(_fact("week_done", "good", "This week's plan is done",
                                 f"You've put in this week's {money(wk['plan'])} for {name}. "
                                 f"Anything extra gets you there with room to spare.",
                                 {"label": "Add a little extra", "action": "fund"}))
            else:
                out.append(_fact("week_left", "medium", f"{money(wk['left'])} to go this week",
                                 f"This week's plan for {name} is {money(wk['plan'])}. "
                                 f"You've added {money(wk['added'])} so far.",
                                 {"label": f"Add {money(wk['left'])}", "action": "fund", "amount": wk["left"]},
                                 {"plan": wk["plan"], "added": wk["added"], "left": wk["left"]}))
        if gs["state"] == "no_date":
            out.append(_fact("no_date", "low", "Add a date to get a weekly plan",
                             f"You have {money(gs['saved'])} of {money(gs['target'])} for {name}. With a goal "
                             f"date, BudgetWise can tell you how much to put in each week.",
                             {"label": "Add a date", "to": "/you"}))

    month = f"{today:%Y-%m}"
    ms = month_summary(month, today)
    if ms["top_everyday"] and ms["count"] >= 5:
        t = ms["top_everyday"]
        quarter = r2(t["amount"] / 4)
        goal = f"for {gs['name']}" if gs else "to save"
        out.append(_fact("top_category", "medium", f"{t['label']} is your biggest everyday spending",
                         f"{money(t['amount'])} so far in {ms['name']}. Spending a quarter less there "
                         f"would leave {money(quarter)} more {goal}.",
                         {"label": "See my spending", "to": "/spending"},
                         {"category": t["label"], "amount": t["amount"], "quarter": quarter}))
    if not db.one("SELECT 1 FROM spending WHERE date>=? LIMIT 1", ((today - timedelta(days=6)).isoformat(),)):
        out.append(_fact("log_spending", "low", "Log what you spend",
                         "Nothing logged in the last week. A few days of logging shows where your money goes, "
                         "or upload a bank statement to see it right away.",
                         {"label": "Log spending", "action": "log"}))
    return out


def review_findings(month: str, today: date | None = None) -> list[dict]:
    """What the code found in one month of spending. The AI review is written from these."""
    ms = month_summary(month, today)
    if not ms["count"]:
        return []
    out = [_fact("total", "low", f"{money(ms['total'])} spent in {ms['name']}{' so far' if ms['is_current'] else ''}",
                 f"That's {_plural(ms['count'], 'purchase')}, about {money(r2(ms['total'] / ms['count']))} each.")]
    t, e = ms["top"], ms["top_everyday"]
    if t and e and t["id"] == e["id"]:
        out.append(_fact("top_everyday", "medium", f"{t['label']} was the biggest category",
                         f"{money(t['amount'])}, which is {t['share']}% of your spending. Spending a quarter "
                         f"less there would free up {money(r2(t['amount'] / 4))}."))
    else:
        if t:
            out.append(_fact("top_category", "low", f"{t['label']} was the biggest category",
                             f"{money(t['amount'])}, which is {t['share']}% of your spending."))
        if e:
            out.append(_fact("top_everyday", "medium", f"{e['label']} was the biggest everyday spending",
                             f"{money(e['amount'])} in {ms['name']}. Spending a quarter less there would free up "
                             f"{money(r2(e['amount'] / 4))}."))
    if ms["biggest"]:
        b = ms["biggest"]
        out.append(_fact("biggest", "low", f"Biggest everyday purchase: {money(b['amount'])}",
                         f"{b['title']} on {b['date_text']}."))
    if ms["frequent"]:
        f = ms["frequent"]
        out.append(_fact("frequent", "medium", f"{f['count']} visits to {f['name']}",
                         f"They added up to {money(f['amount'])}."))
    if ms["previous"]:
        p = ms["previous"]
        word = "more" if p["change"] > 0 else "less"
        out.append(_fact("vs_previous", "good" if p["change"] < 0 else "medium",
                         f"{money(abs(p['change']))} {word} than {p['label']}",
                         f"{money(ms['total'])} in {ms['name']} vs {money(p['total'])} in {p['label']}."))
    fees = next((c for c in ms["categories"] if c["id"] == "fees"), None)
    if fees:
        out.append(_fact("fees", "high", f"{money(fees['amount'])} in bank fees",
                         "Fees buy nothing. Ask your bank about low-balance alerts to avoid them."))
    if ms["card_payments"] and not ms["has_card_import"]:
        out.append(_fact("card_hidden", "low", f"{money(ms['card_payments'])} went to credit card payments",
                         "Upload your credit card statement too, so BudgetWise can see what that money bought."))
    return out


# ------------------------------------------------------------------ can I afford it?
def can_afford(amount: float, today: date | None = None) -> dict:
    """Not yes or no: what this purchase means for the goal, using only numbers already on screen."""
    gs = goal_status(today)
    amount = r2(amount)
    out = {"amount": amount, "text": ""}
    if not gs:
        out["text"] = f"Set up a savings goal and I can tell you what {money(amount)} means for it."
        return out
    name = gs["name"]
    if gs["state"] == "done":
        out["text"] = f"You've already reached {name}, so {money(amount)} won't set your goal back."
        return out
    if amount >= gs["to_go"]:
        share = f"That's more than the {money(gs['to_go'])} you still need for {name}."
    else:
        share = f"{money(amount)} is {round(amount / gs['to_go'] * 100)}% of the {money(gs['to_go'])} you still need for {name}."
    plan = gs["week"]["plan"]
    if plan:
        weeks = amount / plan
        if weeks < 1:
            share += f" It's {round(weeks * 100)}% of one week of your plan ({money(plan)} a week)."
        else:
            share += f" It's about {weeks:.1f} weeks of your plan ({money(plan)} a week)."
    out["text"] = share + " It's your call: if you buy it, adding the same amount to your fund keeps you where you are."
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
                     "title": (f"Starting amount for {r['goal']}" if r["note"] == "Starting amount"
                               else ("Added to " if r["amount"] > 0 else "Took from ") + r["goal"]),
                     "category": "fund", "note": r["note"], "source": "manual", "created": r["created"]})
    rows.sort(key=lambda r: (r["date"], r["created"]), reverse=True)
    return rows[:limit]


def logged_on(d: date) -> bool:
    iso = d.isoformat()
    return any(db.one(f"SELECT 1 FROM {t} WHERE date=? LIMIT 1", (iso,)) for t in ("spending", "income", "fund"))


def quick_buttons() -> list[dict]:
    """The user's most common hand-logged purchases, as one-tap buttons."""
    rows = db.q("SELECT note, category, amount FROM spending WHERE source='manual' AND note IS NOT NULL AND note!='' "
                "ORDER BY created DESC LIMIT 60")
    c = Counter((r["note"].strip().title(), r["category"]) for r in rows)
    out = []
    for (note, cat), _n in c.most_common(4):
        last = next(r["amount"] for r in rows if r["note"].strip().title() == note)
        out.append({"note": note, "category": cat, "amount": r2(last)})
    return out


# ------------------------------------------------------------------ what the AI is allowed to see
def facts_for_ai(today: date | None = None) -> dict:
    """The small fact sheet the AI reads. It holds only the numbers the screens show, already
    written as money, so the AI has nothing to work out and no unrelated number to reuse."""
    today = today or db.today()
    gs = goal_status(today)
    goal = None
    if gs:
        state = {"done": "reached", "no_date": "no goal date set", "past_deadline": "goal date has passed",
                 "on_track": "on track", "behind": "behind"}[gs["state"]]
        goal = {"name": gs["name"], "why": gs["why"], "goal_amount": money(gs["target"]),
                "saved": money(gs["saved"]), "still_to_go": money(gs["to_go"]), "percent_saved": f"{gs['percent']}%",
                "goal_date": gs["deadline_text"], "status": state}
        wk = gs["week"]
        if wk["plan"]:
            goal["this_week"] = {"dates": wk["dates"], "plan": money(wk["plan"]), "added": money(wk["added"]),
                                 "left": money(wk["left"])}
        if gs["schedule"] and gs["schedule"]["finished_weeks"]:
            goal["by_now_you_would_want"] = money(gs["schedule"]["expected"])
            if gs["state"] == "behind":
                goal["behind_by"] = money(gs["schedule"]["behind_by"])
    ms = month_summary(f"{today:%Y-%m}", today)
    spending = "Nothing logged this month yet."
    if ms["count"]:
        spending = {"month": f"{ms['name']} so far", "total": money(ms["total"]), "purchases": ms["count"],
                    "by_category": [{"category": c["label"], "amount": money(c["amount"])} for c in ms["categories"][:5]]}
    return {"today": nice(today), "goal": goal, "spending_this_month": spending,
            "money_in_this_month": money(ms["money_in"]["total"]) if ms["money_in"]["count"] else "None logged."}
