import pytest
from app.policy import determine_recovery_action

def test_policy_insufficient_balance():
    # Attempt 1
    action, reason = determine_recovery_action("insufficient_balance", 1)
    assert action == "smart_retry"
    assert "smart_retry, timed after typical payday" in reason
    
    # Attempt 2
    action, reason = determine_recovery_action("insufficient_balance", 2)
    assert action == "reminder_nudge"
    
    # Attempt 3+
    action, reason = determine_recovery_action("insufficient_balance", 3)
    assert action == "payment_link"

def test_policy_card_issues():
    for reason_str in ["card_expired", "card_blocked"]:
        action, reason = determine_recovery_action(reason_str, 1)
        assert action == "payment_link"
        assert "requires customer to update card details" in reason

def test_policy_mandate_issues():
    action, reason = determine_recovery_action("mandate_expired", 2)
    assert action == "mandate_reauth"
    assert "re-authorize" in reason

def test_policy_technical_issues():
    for reason_str in ["bank_technical_decline", "network_timeout"]:
        # Attempt 1, 2
        action, reason = determine_recovery_action(reason_str, 2)
        assert action == "smart_retry"
        assert "transient issue" in reason
        
        # Attempt 3+
        action, reason = determine_recovery_action(reason_str, 3)
        assert action == "escalate_human"
        assert "integration or deeper issue" in reason

def test_policy_customer_cancelled():
    action, reason = determine_recovery_action("customer_cancelled", 1)
    assert action == "no_action"
    assert "do not harass" in reason

def test_policy_unknown_reason():
    action, reason = determine_recovery_action("some_weird_error", 1)
    assert action == "escalate_human"
    assert "manual review" in reason
