import os
import sys
import csv
import json
from datetime import datetime, timezone

# Ensure we can import app modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.diagnosis import diagnose_failure
from app.policy import determine_recovery_action
from app.guardrails import enforce_guardrails
from app.executors import (
    execute_smart_retry,
    execute_payment_link,
    execute_mandate_reauth,
    execute_reminder_nudge,
    execute_escalate_human
)
from app.db.database import Base, engine, SessionLocal
from app.consumer import log_to_audit_trail

def run_mock():
    # Initialize database
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')
    
    count = 0
    print(f"Reading first 20 failed events from {data_path}...")
    with open(data_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('status') == 'failed':
                record = row
                
                # 1. Diagnosis
                failure_reason, conf, evidence = diagnose_failure(record)
                
                # 2. Policy
                attempt_number = int(record.get("attempt_number", 1))
                proposed_action, proposed_reason = determine_recovery_action(failure_reason, attempt_number)
                
                # 3. Guardrails
                context = {
                    "opt_out": str(record.get("opt_out")).lower() == "true",
                    "failure_reason": failure_reason,
                    "attempt_number": attempt_number,
                    "consecutive_failures": int(record.get("consecutive_failures", attempt_number - 1)),
                    "last_attempt_time": record.get("last_attempt_time", None)
                }
                action, guardrail_log = enforce_guardrails(proposed_action, proposed_reason, context)
                
                # 4. Executor
                result = None
                if action == "smart_retry":
                    result = execute_smart_retry(record)
                elif action == "payment_link":
                    result = execute_payment_link(record)
                elif action == "mandate_reauth":
                    result = execute_mandate_reauth(record)
                elif action == "reminder_nudge":
                    result = execute_reminder_nudge(record)
                elif action == "escalate_human":
                    result = execute_escalate_human(record)
                elif action == "no_action":
                    result = {
                        "action": "no_action", 
                        "status": "ignored", 
                        "timestamp": datetime.now(timezone.utc).isoformat(), 
                        "simulated": True, 
                        "detail": guardrail_log
                    }
                    
                # 5. Database Log
                try:
                    log_to_audit_trail(db, record, failure_reason, conf, evidence, proposed_action, action, guardrail_log, result)
                    count += 1
                except Exception as e:
                    print(f"DB Error: {e}")
                    db.rollback()
                    
                if count >= 20:
                    break
                    
    db.close()
    print(f"Successfully processed {count} events directly into the database without Redis.")

if __name__ == "__main__":
    run_mock()
