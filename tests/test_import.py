"""CSV import: bank and card, no double counting."""
from pathlib import Path

from bw import db, engine, ledger

S = Path(__file__).resolve().parent.parent / "samples"


def _bank():
    return (S / "sample_bank_checking.csv").read_bytes()


def _card():
    return (S / "sample_credit_card.csv").read_bytes()


def test_bank_import_splits_spending_and_income():
    r = ledger.import_csv(_bank(), "bank", "bank.csv")
    assert r["income"] == 7 and r["spending"] > 90
    assert db.one("SELECT COUNT(*) n FROM income")["n"] == 7


def test_reupload_adds_nothing():
    ledger.import_csv(_bank(), "bank", "bank.csv")
    again = ledger.import_csv(_bank(), "bank", "bank.csv")
    assert again["added"] == 0 and again["already_had"] > 0


def test_card_payment_is_not_spending():
    ledger.import_csv(_bank(), "bank", "bank.csv")
    row = db.one("SELECT * FROM spending WHERE merchant LIKE 'PAYMENT TO CHASE CARD%'")
    assert row["category"] == "transfer"
    nov = engine.month_summary("2026-11")
    assert all(c["id"] != "transfer" for c in nov["categories"])
    assert nov["card_payments"] == 250.0


def test_card_import_skips_payments_and_refunds():
    r = ledger.import_csv(_card(), "card", "card.csv")
    assert r["skipped"] == 2 and r["spending"] == 16
    assert db.one("SELECT COUNT(*) n FROM spending WHERE payment='card'")["n"] == 16


def test_hand_logged_purchase_is_matched_not_doubled():
    ledger.add_spending([{"amount": 32.79, "category": "dining", "note": "Dinner", "date": "2026-11-10"}])
    r = ledger.import_csv(_bank(), "bank", "bank.csv")
    assert r["matched_manual"] == 1
    assert db.one("SELECT COUNT(*) n FROM spending WHERE ABS(amount-32.79)<0.001")["n"] == 1
    assert ledger.import_csv(_bank(), "bank", "bank.csv")["added"] == 0


def test_odd_files():
    import os
    import pytest
    with pytest.raises(ledger.ImportError_):
        ledger.import_csv(os.urandom(400) + b"\x00", "bank", "x.csv")
    r = ledger.import_csv(b"Date;Description;Amount\n11/01/2026;STARBUCKS;-5.00\n11/02/2026;WAWA;-30.00\n", "bank", "s.csv")
    assert r["spending"] == 2
