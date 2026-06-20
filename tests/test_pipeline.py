"""Tests for the deterministic core: store, detectors, security, engine.
These run with NO model key and NO network -- they prove the pipeline works."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ledger import finance_store, detectors, security, engine_offline


def setup_module(_):
    finance_store.init_db()


def test_redaction_masks_sensitive_fields():
    red = security.redact({"vendor": "Acme", "account_number": "1234567890",
                            "email": "a@b.com"})
    assert red["account_number"] == "****7890"
    assert red["email"] != "a@b.com"  # email value is masked
    assert red["vendor"] == "Acme"  # non-sensitive untouched


def test_value_gate():
    assert security.must_escalate_on_value(25000) is True
    assert security.must_escalate_on_value(850) is False


def test_least_privilege():
    security.assert_allowed("policy", "get_policy")          # ok
    try:
        security.assert_allowed("decision", "search_transactions")
        assert False, "should have raised"
    except PermissionError:
        pass


def test_clean_invoice_approves():
    item = {"id": "T1", "vendor": "Acme Supplies", "amount": 850.0,
            "date": "2026-06-10", "category": "office_supplies", "has_receipt": True}
    assert engine_offline.decide(item)["decision"] == "APPROVE"


def test_duplicate_invoice_rejects():
    item = {"id": "T2", "vendor": "Globex Cloud", "amount": 4300.0,
            "date": "2026-06-15", "category": "software", "has_receipt": True}
    res = engine_offline.decide(item)
    assert res["decision"] == "REJECT"
    assert res["duplicates"], "should find the seeded duplicate"


def test_high_value_escalates_even_if_clean():
    item = {"id": "T3", "vendor": "Stellar Hardware", "amount": 25000.0,
            "date": "2026-06-18", "category": "equipment", "has_receipt": True}
    assert engine_offline.decide(item)["decision"] == "ROUTE_TO_HUMAN"


def test_missing_receipt_rejects():
    item = {"id": "T4", "vendor": "New Vendor", "amount": 500.0,
            "date": "2026-06-12", "category": "office_supplies", "has_receipt": False}
    assert engine_offline.decide(item)["decision"] == "REJECT"
