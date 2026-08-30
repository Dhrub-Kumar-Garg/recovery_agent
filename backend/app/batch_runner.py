import os
import csv
import random
import time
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

DATA_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')


def _load_failed_rows() -> list[dict]:
    """Load all failed transaction rows from the CSV."""
    rows = []
    if not os.path.exists(DATA_PATH):
        return rows
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('status') == 'failed':
                rows.append(row)
    return rows


def simulate_batch(max_retries: int = 3, cooldown_hours: int = 24) -> dict:
    """Instantly projects revenue and friction based on policy sliders."""
    recovered_revenue = 0.0
    total_friction = 0.0

    try:
        rows = _load_failed_rows()
        for record in rows:
            attempt_number = int(record.get("attempt_number", 1))
            failure_reason, conf, _ = diagnose_failure(record)

            context = {
                "opt_out": str(record.get("opt_out", "")).lower() == "true",
                "failure_reason": failure_reason,
                "attempt_number": attempt_number,
                "consecutive_failures": int(record.get("consecutive_failures", max(0, attempt_number - 1))),
                "last_attempt_time": record.get("last_attempt_time", None),
                "confidence": conf,
                "max_retries": max_retries,
                "cooldown_hours": cooldown_hours
            }

            proposed_action, proposed_reason = determine_recovery_action(failure_reason, attempt_number)
            action, _ = enforce_guardrails(proposed_action, proposed_reason, context)

            if action != "no_action":
                total_friction += float(record.get("amount", 0.0)) * attempt_number

            if action not in ("no_action", "escalate_human"):
                amt = float(record.get("amount", 0.0))
                if (amt % 10) < 6:  # deterministic ~60% success
                    recovered_revenue += amt
    except Exception as e:
        print(f"Simulation error: {e}")

    return {
        "revenue_recovered": recovered_revenue,
        "customer_friction_score": total_friction
    }


def _process_single_record(record: dict, batch_id: str, db, max_retries: int, cooldown_hours: int):
    """Process one transaction through the full pipeline. Returns stats dict."""
    failure_reason, conf, evidence = diagnose_failure(record)
    attempt_number = int(record.get("attempt_number", 1))
    proposed_action, proposed_reason = determine_recovery_action(failure_reason, attempt_number)

    context = {
        "opt_out": str(record.get("opt_out", "")).lower() == "true",
        "failure_reason": failure_reason,
        "attempt_number": attempt_number,
        "consecutive_failures": int(record.get("consecutive_failures", max(0, attempt_number - 1))),
        "last_attempt_time": record.get("last_attempt_time", None),
        "confidence": conf,
        "max_retries": max_retries,
        "cooldown_hours": cooldown_hours
    }
    action, guardrail_log = enforce_guardrails(proposed_action, proposed_reason, context)

    # Execute action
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

    # Persist to DB
    txn_id = str(record.get("transaction_id", "unknown"))
    if not db.query(Transaction).filter_by(transaction_id=txn_id).first():
        txn = Transaction(
            transaction_id=txn_id,
            batch_id=batch_id,
            customer_id=str(record.get("customer_id", "")),
            amount=float(record.get("amount", 0.0)),
            scheduled_date=str(record.get("scheduled_date", "")),
            attempt_number=attempt_number,
            status=str(record.get("status", "")),
            failure_reason=str(record.get("failure_reason", "")),
            payment_method=str(record.get("payment_method", "unknown"))
        )
        db.add(txn)
    else:
        db.query(Transaction).filter_by(transaction_id=txn_id).update({"batch_id": batch_id})

    diag = Diagnosis(transaction_id=txn_id, predicted_reason=failure_reason, confidence=conf, evidence=evidence)
    db.add(diag)

    guardrail_status = "blocked" if action != proposed_action and action in ("no_action", "escalate_human") else "passed"
    decision = Decision(transaction_id=txn_id, action=action, reason_string=guardrail_log, guardrail_status=guardrail_status)
    db.add(decision)

    act = Action(
        transaction_id=txn_id,
        action=action,
        status=result.get("status", "unknown"),
        simulated=result.get("simulated", True),
        detail=result.get("detail", "")
    )
    db.add(act)
    db.commit()

    return {
        "txn_id": txn_id,
        "action": action,
        "status": result.get("status") if result else "unknown",
        "amount": float(record.get("amount", 0.0)),
        "attempt_number": attempt_number,
        "recovered": action not in ("no_action", "escalate_human") and result.get("status") == "success",
        "proposed_action": proposed_action,
        "guardrail_status": guardrail_status,
        "failure_reason": failure_reason,
        "confidence": round(conf, 2),
    }


def process_batch_in_process(batch_id: str, count: int, max_retries: int = 3, cooldown_hours: int = 24, manager=None):
    """Process a batch of failed transactions from the CSV."""
    db = SessionLocal()

    if not os.path.exists(DATA_PATH):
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
        rows = _load_failed_rows()
        random.shuffle(rows)

        for row in rows[:count]:
            row["batch_id"] = batch_id
            try:
                stats = _process_single_record(row, batch_id, db, max_retries, cooldown_hours)

                processed += 1
                total_revenue += stats["amount"]

                # Naive baseline comparison
                if str(row.get("opt_out", "")).lower() != "true":
                    if random.random() < 0.45:
                        naive_recovered += 1
                        naive_recovered_revenue += stats["amount"]

                # Live stream delay
                time.sleep(0.05)

                if stats["action"] != "no_action":
                    total_friction += stats["amount"] * stats["attempt_number"]

                if stats["recovered"]:
                    recovered += 1
                    recovered_revenue += stats["amount"]

                if manager:
                    try:
                        run(manager.broadcast, batch_id, {
                            "type": "progress",
                            "processed": processed,
                            "total": count,
                            "recovered_count": recovered,
                            "recovered_revenue": recovered_revenue,
                            "total_revenue": total_revenue,
                            "transaction_id": stats["txn_id"],
                            "action": stats["action"],
                            "status": stats["status"],
                            "failure_reason": stats.get("failure_reason", ""),
                            "confidence": stats.get("confidence", 0),
                            "proposed_action": stats.get("proposed_action", ""),
                            "amount": stats.get("amount", 0),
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


def process_single_live(batch_id: str, max_retries: int = 3, cooldown_hours: int = 24, manager=None):
    """Process a single random failed transaction for Live Mode."""
    db = SessionLocal()
    try:
        rows = _load_failed_rows()
        if not rows:
            return None
        row = random.choice(rows)
        row["batch_id"] = batch_id

        stats = _process_single_record(row, batch_id, db, max_retries, cooldown_hours)

        # Update batch run stats
        br = db.query(BatchRun).filter_by(batch_id=batch_id).first()
        if br:
            br.recovered_count = (br.recovered_count or 0) + (1 if stats["recovered"] else 0)
            br.recovered_amount = (br.recovered_amount or 0) + (stats["amount"] if stats["recovered"] else 0)
            db.commit()

        if manager:
            try:
                processed = db.query(Transaction).filter_by(batch_id=batch_id).count()
                run(manager.broadcast, batch_id, {
                    "type": "progress",
                    "processed": processed,
                    "total": 9999,
                    "recovered_count": br.recovered_count if br else 0,
                    "recovered_revenue": br.recovered_amount if br else 0,
                    "total_revenue": 0,
                    "transaction_id": stats["txn_id"],
                    "action": stats["action"],
                    "status": stats["status"],
                    "failure_reason": stats.get("failure_reason", ""),
                    "confidence": stats.get("confidence", 0),
                    "proposed_action": stats.get("proposed_action", ""),
                    "amount": stats.get("amount", 0),
                })
            except Exception:
                pass

        return stats
    except Exception as e:
        db.rollback()
        print(f"Live processing error: {e}")
        return None
    finally:
        db.close()
