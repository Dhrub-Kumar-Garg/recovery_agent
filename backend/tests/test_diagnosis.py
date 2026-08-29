import pytest
from app.diagnosis import diagnose_failure

def test_diagnose_insufficient_balance():
    record = {
        "status": "failed",
        "scheduled_date": "2024-05-01",
        "payment_method": "upi_autopay",
        "attempt_number": 2
    }
    reason, confidence, evidence = diagnose_failure(record)
    assert reason == "insufficient_balance"
    assert confidence == 0.8
    assert "high-risk period" in evidence

def test_diagnose_card_issues():
    record = {
        "status": "failed",
        "scheduled_date": "2024-05-15",
        "payment_method": "saved_card",
        "attempt_number": 1
    }
    reason, confidence, evidence = diagnose_failure(record)
    assert reason == "card_expired"
    assert confidence == 0.6
    assert "saved_card" in evidence

def test_diagnose_mandate_issues():
    record = {
        "status": "failed",
        "scheduled_date": "2024-05-15",
        "payment_method": "upi_autopay",
        "attempt_number": 1
    }
    reason, confidence, evidence = diagnose_failure(record)
    assert reason == "mandate_expired"
    assert confidence == 0.6
    assert "upi_autopay" in evidence

def test_diagnose_bank_technical_decline():
    record = {
        "status": "failed",
        "scheduled_date": "2024-05-15",
        "payment_method": "unknown_method",
        "attempt_number": 2
    }
    reason, confidence, evidence = diagnose_failure(record)
    assert reason == "bank_technical_decline"
    assert confidence == 0.5
    assert "Attempt 2 failures" in evidence

def test_successful_transaction():
    record = {
        "status": "success"
    }
    reason, confidence, evidence = diagnose_failure(record)
    assert reason == "none"
    assert confidence == 1.0
