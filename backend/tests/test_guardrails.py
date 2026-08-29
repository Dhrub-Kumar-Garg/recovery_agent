import pytest
from datetime import datetime, timedelta
from app.guardrails import enforce_guardrails

def test_guardrail_opt_out():
    # Attempting a safe action on an opted-out user
    context = {"opt_out": True, "attempt_number": 1}
    action, log = enforce_guardrails("smart_retry", "test reason", context)
    assert action == "no_action"
    assert "opted out" in log

def test_guardrail_customer_cancelled():
    # Attempting a safe action on a cancelled user
    context = {"failure_reason": "customer_cancelled", "attempt_number": 1}
    action, log = enforce_guardrails("smart_retry", "test reason", context)
    assert action == "no_action"
    assert "opted out or cancelled" in log

def test_guardrail_max_attempts():
    # 4th attempt (which violates max 3)
    context = {"attempt_number": 4, "consecutive_failures": 3}
    action, log = enforce_guardrails("smart_retry", "test reason", context)
    assert action == "escalate_human"
    assert "Max 3 recovery attempts reached" in log

def test_guardrail_consecutive_failures():
    # Attempt 3, but already has 3 consecutive failures somehow 
    context = {"attempt_number": 3, "consecutive_failures": 3}
    action, log = enforce_guardrails("payment_link", "test reason", context)
    assert action == "escalate_human"
    assert "Max 3 recovery attempts reached" in log

def test_guardrail_cooldown_violation():
    now = datetime.now()
    twelve_hours_ago = now - timedelta(hours=12)
    
    context = {
        "attempt_number": 2, 
        "last_attempt_time": twelve_hours_ago,
        "current_time": now
    }
    
    action, log = enforce_guardrails("payment_link", "test reason", context)
    assert action == "no_action"
    assert "24-hour cooldown violated" in log

def test_guardrail_cooldown_safe():
    now = datetime.now()
    two_days_ago = now - timedelta(days=2)
    
    context = {
        "attempt_number": 2, 
        "last_attempt_time": two_days_ago,
        "current_time": now
    }
    
    action, log = enforce_guardrails("payment_link", "safe proposed reason", context)
    assert action == "payment_link"
    assert log == "safe proposed reason"

def test_guardrail_safe_pass_through():
    context = {"attempt_number": 1}
    action, log = enforce_guardrails("smart_retry", "safe proposed reason", context)
    assert action == "smart_retry"
    assert log == "safe proposed reason"
