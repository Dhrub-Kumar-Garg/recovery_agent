import sys
import os
import pytest

# Ensure app is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.executors import (
    execute_smart_retry,
    execute_payment_link,
    execute_mandate_reauth,
    execute_reminder_nudge,
    execute_escalate_human,
    SUPPORT_QUEUE
)

def test_executors_independently():
    record = {
        "transaction_id": "txn_mock123",
        "customer_id": "cust_mock456",
        "amount": 999
    }
    
    # 1. Smart Retry
    res1 = execute_smart_retry(record, success_prob=1.0)
    assert res1["action"] == "smart_retry"
    assert res1["status"] == "success"
    assert res1["simulated"] is True
    
    # 2. Payment Link
    res2 = execute_payment_link(record)
    assert res2["action"] == "payment_link"
    assert "https://rzp.io/mock/" in res2["detail"]
    assert res2["simulated"] is True
    
    # 3. Mandate Re-auth
    res3 = execute_mandate_reauth(record)
    assert res3["action"] == "mandate_reauth"
    assert "https://rzp.io/reauth/" in res3["detail"]
    assert res3["simulated"] is True
    
    # 4. Reminder Nudge
    res4 = execute_reminder_nudge(record)
    assert res4["action"] == "reminder_nudge"
    assert "Friendly reminder" in res4["detail"]
    assert res4["simulated"] is True
    
    # 5. Escalate to Human
    res5 = execute_escalate_human(record)
    assert res5["action"] == "escalate_human"
    assert "ticket ID" in res5["detail"]
    assert res5["simulated"] is True
    
    # Verify support queue side-effect
    assert len(SUPPORT_QUEUE) > 0
    assert SUPPORT_QUEUE[-1]["transaction_id"] == "txn_mock123"

def main():
    print("--- Testing Executors in Sequence ---")
    record = {"transaction_id": "txn_sample", "customer_id": "cust_sample", "amount": 1499}
    
    print("\n1. Smart Retry")
    print(execute_smart_retry(record, success_prob=0.8))
    
    print("\n2. Payment Link")
    print(execute_payment_link(record))
    
    print("\n3. Mandate Re-auth")
    print(execute_mandate_reauth(record))
    
    print("\n4. Reminder Nudge")
    print(execute_reminder_nudge(record))
    
    print("\n5. Escalate to Human")
    print(execute_escalate_human(record))
    
    print(f"\nSupport Queue state: {SUPPORT_QUEUE}")

if __name__ == "__main__":
    main()
