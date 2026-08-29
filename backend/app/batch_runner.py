import os
import csv
from datetime import datetime, timezone
from anyio.from_thread import run

from app.db.database import SessionLocal
from app.db.models import BatchRun, Transaction, Diagnosis, Decision, Action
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

def simulate_batch(max_retries: int = 3, cooldown_hours: int = 24) -> dict:
    data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')
    recovered_revenue = 0.0
    total_friction = 0.0
    
    try:
        with open(data_path, 'r') as f:
            reader = csv.DictReader(f)
            for record in reader:
                if str(record.get("status", "")).lower() == "success":
                    continue
                attempt_number = int(record.get("attempt_number", 1))
                failure_reason = str(record.get("failure_reason", ""))
                conf, predicted = predict_failure_reason(failure_reason)
                
                context = {
                    "opt_out": str(record.get("opt_out")).lower() == "true",
                    "failure_reason": predicted,
                    "attempt_number": attempt_number,
                    "consecutive_failures": int(record.get("consecutive_failures", attempt_number - 1)),
                    "last_attempt_time": record.get("last_attempt_time", None),
                    "confidence": conf,
                    "max_retries": max_retries,
                    "cooldown_hours": cooldown_hours
                }
                
                proposed_action = get_policy_action(predicted)
                action, _ = enforce_guardrails(proposed_action, predicted, context)
                
                if action != "no_action":
                    total_friction += float(record.get("amount", 0.0)) * attempt_number
                    
                if action != "no_action" and action != "escalate_human":
                    # Deterministic mock success
                    amt = float(record.get("amount", 0.0))
                    if (amt % 10) < 6: # ~60% success
                        recovered_revenue += amt
    except Exception as e:
        print(f"Simulation error: {e}")
        
    return {
        "revenue_recovered": recovered_revenue,
        "customer_friction_score": total_friction
    }

def process_batch_in_process(batch_id: str, count: int, max_retries: int = 3, cooldown_hours: int = 24, manager=None):
    db = SessionLocal()
    data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')
    
    if not os.path.exists(data_path):
        db.query(BatchRun).filter_by(batch_id=batch_id).update({"status": "failed", "finished_at": datetime.now(timezone.utc)})
        db.commit()
        db.close()
        return

    processed = 0
    recovered = 0
    exceptions = 0
    recovered_revenue = 0.0
    total_revenue = 0.0
    naive_recovered = 0
    naive_recovered_revenue = 0.0
    total_friction = 0.0
    
    try:
        with open(data_path, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('status') == 'failed':
                    record = row
                    record["batch_id"] = batch_id
                    
                    try:
                        failure_reason, conf, evidence = diagnose_failure(record)
                        attempt_number = int(record.get("attempt_number", 1))
                        proposed_action, proposed_reason = determine_recovery_action(failure_reason, attempt_number)
                        
                        context = {
                            "opt_out": str(record.get("opt_out")).lower() == "true",
                            "failure_reason": failure_reason,
                            "attempt_number": attempt_number,
                            "consecutive_failures": int(record.get("consecutive_failures", attempt_number - 1)),
                            "last_attempt_time": record.get("last_attempt_time", None),
                            "confidence": conf,
                            "max_retries": max_retries,
                            "cooldown_hours": cooldown_hours
                        }
                        action, guardrail_log = enforce_guardrails(proposed_action, proposed_reason, context)
                        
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
                            
                        txn_id = str(record.get("transaction_id", "unknown"))
                        if not db.query(Transaction).filter_by(transaction_id=txn_id).first():
                            txn = Transaction(
                                transaction_id=txn_id,
                                batch_id=batch_id,
                                customer_id=str(record.get("customer_id", "")),
                                amount=float(record.get("amount", 0.0)),
                                scheduled_date=str(record.get("scheduled_date", "")),
                                attempt_number=int(record.get("attempt_number", 1)),
                                status=str(record.get("status", "")),
                                failure_reason=str(record.get("failure_reason", "")),
                                payment_method=str(record.get("payment_method", "unknown"))
                            )
                            db.add(txn)
                        else:
                            db.query(Transaction).filter_by(transaction_id=txn_id).update({"batch_id": batch_id})
                            
                        diag = Diagnosis(transaction_id=txn_id, predicted_reason=failure_reason, confidence=conf, evidence=evidence)
                        db.add(diag)
                        
                        guardrail_status = "blocked" if action != proposed_action and action in ["no_action", "escalate_human"] else "passed"
                        decision = Decision(transaction_id=txn_id, action=action, reason_string=guardrail_log, guardrail_status=guardrail_status)
                        db.add(decision)
                        
                        act = Action(transaction_id=txn_id, action=action, status=result.get("status", "unknown"), simulated=result.get("simulated", True), detail=result.get("detail", ""))
                        db.add(act)
                        
                        db.commit()
                        
                        processed += 1
                        total_revenue += float(record.get("amount", 0.0))
                        
                        # Simulate naive blind retry probability (baseline of 45% success if we just retried everything not opted-out)
                        if str(record.get("opt_out")).lower() != "true":
                            import random
                            if random.random() < 0.45:
                                naive_recovered += 1
                                naive_recovered_revenue += float(record.get("amount", 0.0))
                        
                        if action != "no_action":
                            total_friction += float(record.get("amount", 0.0)) * attempt_number
                        
                        if action != "no_action" and action != "escalate_human" and result.get("status") == "success":
                            recovered += 1
                            recovered_revenue += float(record.get("amount", 0.0))
                            
                        if manager:
                            try:
                                run(manager.broadcast, batch_id, {
                                    "type": "progress",
                                    "processed": processed,
                                    "total": count,
                                    "recovered_count": recovered,
                                    "recovered_revenue": recovered_revenue,
                                    "total_revenue": total_revenue,
                                    "transaction_id": txn_id,
                                    "action": action,
                                    "status": result.get("status") if result else "unknown"
                                })
                            except Exception:
                                pass
                        
                    except Exception as e:
                        db.rollback()
                        exceptions += 1
                        print(f"Error processing {row.get('transaction_id')}: {e}")
                        
                    if processed >= count:
                        break
                        
        db.query(BatchRun).filter_by(batch_id=batch_id).update({
            "status": "completed",
            "finished_at": datetime.now(timezone.utc),
            "recovered_count": recovered,
            "recovered_amount": recovered_revenue,
            "exceptions_count": exceptions,
            "naive_recovered_count": naive_recovered,
            "naive_recovered_amount": naive_recovered_revenue,
            "customer_friction_score": total_friction
        })
        db.commit()
        if manager:
            try:
                run(manager.broadcast, batch_id, {"type": "completed", "processed": processed})
            except Exception:
                pass
        
    except Exception as e:
        db.query(BatchRun).filter_by(batch_id=batch_id).update({"status": "failed", "finished_at": datetime.now(timezone.utc)})
        db.commit()
        print(f"Batch {batch_id} failed: {e}")
    finally:
        db.close()
