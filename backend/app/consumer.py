import os
import sys
import json
import redis
import time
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
from app.db.database import engine, Base, SessionLocal
from app.db.models import Transaction, Diagnosis, Decision, Action

# Initialize database schema
Base.metadata.create_all(bind=engine)

def log_to_audit_trail(db, record, failure_reason, conf, evidence, proposed_action, action, guardrail_log, result):
    txn_id = str(record.get("transaction_id", "unknown"))
    
    # 1. Transaction
    if not db.query(Transaction).filter_by(transaction_id=txn_id).first():
        txn = Transaction(
            transaction_id=txn_id,
            customer_id=str(record.get("customer_id", "")),
            amount=float(record.get("amount", 0.0)),
            scheduled_date=str(record.get("scheduled_date", "")),
            attempt_number=int(record.get("attempt_number", 1)),
            status=str(record.get("status", "")),
            failure_reason=str(record.get("failure_reason", ""))
        )
        db.add(txn)
        
    # 2. Diagnosis
    diag = Diagnosis(
        transaction_id=txn_id,
        predicted_reason=failure_reason,
        confidence=conf,
        evidence=evidence
    )
    db.add(diag)
    
    # 3. Decision
    # If the action changed to no_action/escalate_human from what was proposed, it's blocked
    guardrail_status = "blocked" if action != proposed_action and action in ["no_action", "escalate_human"] else "passed"
    decision = Decision(
        transaction_id=txn_id,
        action=action,
        reason_string=guardrail_log,
        guardrail_status=guardrail_status
    )
    db.add(decision)
    
    # 4. Action
    act = Action(
        transaction_id=txn_id,
        action=action,
        status=result.get("status", "unknown"),
        simulated=result.get("simulated", True),
        detail=result.get("detail", "")
    )
    db.add(act)
    
    db.commit()

def run_consumer():
    r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
    
    stream_in = "payment.failures"
    stream_out = "recovery.outcomes"
    group_name = "recovery_workers"
    consumer_name = "worker_1"
    
    try:
        r.xgroup_create(stream_in, group_name, id='0-0', mkstream=True)
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise
            
    print(f"[*] Started consumer '{consumer_name}' for group '{group_name}' on stream '{stream_in}'")
    print(f"[*] Database initialized: {engine.url}")
    
    while True:
        try:
            messages = r.xreadgroup(group_name, consumer_name, {stream_in: '>'}, count=1, block=5000)
            if not messages:
                continue
                
            for stream, msg_list in messages:
                for msg_id, msg_data in msg_list:
                    print(f"\n[->] Processing event {msg_id}")
                    
                    record_str = msg_data.get("record")
                    if not record_str:
                        print("Empty record, skipping.")
                        r.xack(stream_in, group_name, msg_id)
                        continue
                        
                    record = json.loads(record_str)
                    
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
                    
                    # 5. Database Audit Trail
                    db = SessionLocal()
                    try:
                        log_to_audit_trail(db, record, failure_reason, conf, evidence, proposed_action, action, guardrail_log, result)
                    except Exception as db_e:
                        print(f"[!] Database write failed: {db_e}")
                        db.rollback()
                    finally:
                        db.close()
                    
                    # 6. Publish Outcome to Stream
                    if result:
                        outcome_payload = {k: str(v) for k, v in result.items()}
                        outcome_payload["transaction_id"] = str(record.get("transaction_id", "unknown"))
                        outcome_payload["guardrail_log"] = str(guardrail_log)
                        outcome_payload["diagnosed_reason"] = str(failure_reason)
                        
                        out_id = r.xadd(stream_out, outcome_payload)
                        print(f"[<-] Published outcome for txn '{record.get('transaction_id')}' -> Action: {action} (ID: {out_id})")
                        
                    # Ack message
                    r.xack(stream_in, group_name, msg_id)
                    
        except KeyboardInterrupt:
            print("Shutting down consumer...")
            break
        except redis.exceptions.ConnectionError:
            print("[!] Redis connection failed. Is Redis running?")
            time.sleep(2)
        except Exception as e:
            print(f"[!] Error processing message: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(1)

if __name__ == "__main__":
    run_consumer()
