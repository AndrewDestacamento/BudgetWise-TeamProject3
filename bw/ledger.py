"""Every write to the database goes through here, after the API has validated it.

The AI cannot call any of these functions.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from . import db
from .categories import CATEGORIES, clean_description, merchant_key, pretty_merchant, rule_category
from .importer import ImportError_, parse_csv


# ------------------------------------------------------------------ goals and fund
def create_goal(name: str, target: float, deadline: str | None, saved: float = 0.0, why: str | None = None) -> str:
    gid = db.new_id()
    today = db.today().isoformat()
    db.x("UPDATE goals SET status='paused' WHERE status='active'")
    db.x("INSERT INTO goals(id,name,target,deadline,why,created,status) VALUES(?,?,?,?,?,?, 'active')",
         (gid, name.strip()[:60], round(target, 2), deadline, (why or "").strip()[:140] or None, today + "T00:00:00"))
    if saved and saved > 0:
        db.x("INSERT INTO fund(id,goal_id,amount,date,note,created) VALUES(?,?,?,?,?,?)",
             (db.new_id(), gid, round(saved, 2), today, "Starting amount", db.now()))
    return gid


def update_goal(gid: str, **fields) -> None:
    allowed = {k: v for k, v in fields.items() if k in ("name", "target", "deadline", "why") and v is not ...}
    for k, v in allowed.items():
        db.x(f"UPDATE goals SET {k}=? WHERE id=?", (v, gid))


def finish_goal(gid: str) -> None:
    db.x("UPDATE goals SET status='done', finished=? WHERE id=?", (db.today().isoformat(), gid))


def move_fund(gid: str, amount: float, when: str, note: str | None = None) -> str:
    fid = db.new_id()
    db.x("INSERT INTO fund(id,goal_id,amount,date,note,created) VALUES(?,?,?,?,?,?)",
         (fid, gid, round(amount, 2), when, (note or "").strip()[:80] or None, db.now()))
    return fid


# ------------------------------------------------------------------ spending and income
def add_spending(items: list[dict]) -> list[str]:
    ids = []
    for it in items:
        sid = db.new_id()
        db.x("INSERT INTO spending(id,date,amount,category,note,merchant,payment,source,created) "
             "VALUES(?,?,?,?,?,?,?,?,?)",
             (sid, it["date"], round(it["amount"], 2), it["category"], (it.get("note") or "").strip()[:60] or None,
              None, it.get("payment") or "account", "manual", db.now()))
        ids.append(sid)
    return ids


def add_income(amount: float, when: str, note: str | None) -> str:
    iid = db.new_id()
    db.x("INSERT INTO income(id,date,amount,note,source,created) VALUES(?,?,?,?,?,?)",
         (iid, when, round(amount, 2), (note or "").strip()[:60] or None, "manual", db.now()))
    return iid


def delete(kind: str, eid: str) -> dict | None:
    table = {"spend": "spending", "income": "income", "fund": "fund"}[kind]
    row = db.one(f"SELECT * FROM {table} WHERE id=?", (eid,))
    if row:
        db.x(f"DELETE FROM {table} WHERE id=?", (eid,))
    return row


def restore(kind: str, row: dict) -> bool:
    """Put back a row that delete() returned (the Undo button). Only the table's real columns
    are accepted, and the row must be complete, so nothing else can be written this way."""
    table = {"spend": "spending", "income": "income", "fund": "fund"}[kind]
    with db.connect() as con:
        info = con.execute(f"PRAGMA table_info({table})").fetchall()
    allowed = {c["name"] for c in info}
    required = {c["name"] for c in info if c["notnull"] and c["dflt_value"] is None}
    if not row or not set(row) <= allowed or not required <= set(row):
        return False
    if not isinstance(row.get("amount"), (int, float)) or (kind != "fund" and row["amount"] <= 0):
        return False
    cols = [c for c in row]
    db.x(f"INSERT OR REPLACE INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
         tuple(row[c] for c in cols))
    return True


# ------------------------------------------------------------------ CSV import
CARD_PAYMENT = re.compile(
    r"PAYMENT TO .*(CARD|CHASE|AMEX|DISCOVER|CAPITAL ONE|CITI)|CREDIT CARD PMT|CARD PAYMENT|CARD PMT|"
    r"AUTOPAY.*(CHASE|CAPITAL ONE|DISCOVER|AMEX|CITI|CARD)|CAPITAL ONE.*(PMT|PAYMENT)|DISCOVER.*(PMT|PAYMENT)|"
    r"AMEX EPAYMENT|AMERICAN EXPRESS.*PAYMENT|CITI.*(PMT|PAYMENT)|CHASE CREDIT CRD|EPAY")
MONEY_IN = re.compile(r"ZELLE.*FROM|VENMO.*(CASHOUT|CASH OUT|TRANSFER)|CASH APP|MOBILE DEPOSIT|ATM DEPOSIT|DEPOSIT")
CARD_SIDE_PAYMENT = re.compile(r"PAYMENT|AUTOPAY|THANK YOU|AUTOMATIC PAY|ONLINE PMT|CREDIT BALANCE")


def import_csv(raw: bytes, kind: str, filename: str) -> dict:
    """Read a bank or credit card CSV. Returns counts and what was found.

    - kind 'bank': money out = spending, money in = income (payroll, gig payouts, deposits).
      Payments to credit cards are kept as transfers so they are not counted twice.
    - kind 'card': purchases = spending (paid by card). Card payments and refunds are skipped.
    - Rows already imported (same date, amount and merchant) are skipped, so uploading the
      same file twice, or two overlapping exports, never doubles anything.
    - A row that matches something typed by hand (same amount, within a day) is linked to it
      instead of added again.
    """
    parsed = parse_csv(raw)
    txns = parsed["transactions"]
    imp = db.new_id()
    added = dupes = matched = skipped = income_n = spend_n = 0

    if kind == "card":
        signs = Counter(1 if t["amount"] > 0 else -1 for t in txns
                        if not CARD_SIDE_PAYMENT.search(clean_description(t["description"])))
        purchase_sign = -1 if signs[-1] >= signs[1] else 1

    seen = Counter()
    for t in txns:
        desc = t["description"]
        clean = clean_description(desc)
        amount = t["amount"]
        iso = t["date"].isoformat()
        key0 = f"{kind}|{iso}|{abs(amount):.2f}|{merchant_key(desc)}"
        seen[key0] += 1
        key = f"{key0}#{seen[key0]}"
        if db.one("SELECT 1 FROM spending WHERE dedupe=? UNION SELECT 1 FROM income WHERE dedupe=?", (key, key)):
            dupes += 1
            continue

        if kind == "card":
            if (amount > 0) != (purchase_sign > 0) or CARD_SIDE_PAYMENT.search(clean):
                skipped += 1          # card payment or refund
                continue
            spend = abs(amount)
            cat = rule_category(desc, -spend) or "other"
            if cat in ("income", "transfer"):
                cat = "other"
            if _link_manual(iso, spend, desc, key):
                matched += 1
                continue
            _insert_spend(iso, spend, cat, desc, "card", imp, key)
            added += 1
            spend_n += 1
            continue

        # bank account
        if amount > 0:
            cat = rule_category(desc, amount)
            if cat == "income" or (cat != "transfer" and MONEY_IN.search(clean)):
                db.x("INSERT INTO income(id,date,amount,note,source,import_id,dedupe,created) VALUES(?,?,?,?,?,?,?,?)",
                     (db.new_id(), iso, round(amount, 2), pretty_merchant(desc)[:60], "csv", imp, key, db.now()))
                added += 1
                income_n += 1
            else:
                skipped += 1          # small refunds, transfers in
            continue
        spend = -amount
        if CARD_PAYMENT.search(clean):
            _insert_spend(iso, spend, "transfer", desc, "account", imp, key, note="Credit card payment")
            added += 1
            continue
        cat = rule_category(desc, amount) or "other"
        if _link_manual(iso, spend, desc, key):
            matched += 1
            continue
        _insert_spend(iso, spend, cat, desc, "account", imp, key)
        added += 1
        spend_n += 1

    det = parsed["detected"]
    db.x("INSERT INTO imports(id,filename,kind,rows,added,skipped,first_date,last_date,created) VALUES(?,?,?,?,?,?,?,?,?)",
         (imp, (filename or "upload.csv")[:80], kind, det["rows"], added, dupes + skipped, det["first_date"],
          det["last_date"], db.now()))
    return {"id": imp, "kind": kind, "rows": det["rows"], "added": added, "spending": spend_n, "income": income_n,
            "already_had": dupes, "matched_manual": matched, "skipped": skipped,
            "first_date": det["first_date"], "last_date": det["last_date"], "columns": det}


def _insert_spend(iso, amount, cat, desc, payment, imp, key, note=None):
    db.x("INSERT INTO spending(id,date,amount,category,note,merchant,payment,source,import_id,dedupe,created) "
         "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
         (db.new_id(), iso, round(amount, 2), cat if cat in CATEGORIES else "other", note, desc[:120], payment,
          "csv", imp, key, db.now()))


def _link_manual(iso: str, amount: float, desc: str, key: str) -> bool:
    """If the user already typed this purchase by hand, attach the bank's merchant name to it."""
    d = date.fromisoformat(iso)
    row = db.one("SELECT id FROM spending WHERE source='manual' AND merchant IS NULL AND ABS(amount-?)<0.005 "
                 "AND date BETWEEN date(?, '-1 day') AND date(?, '+1 day') LIMIT 1", (amount, d.isoformat(), d.isoformat()))
    if not row:
        return False
    db.x("UPDATE spending SET merchant=?, source='manual+csv', dedupe=? WHERE id=?", (desc[:120], key, row["id"]))
    return True


__all__ = ["ImportError_"]
