from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Dict, Any
from app.db.models import BatchRun, Transaction, Diagnosis, Decision, Action

def compute_batch_metrics(batch_id: str, db: Session) -> Dict[str, Any]:
    br = db.query(BatchRun).filter_by(batch_id=batch_id).first()
    if not br:
        return None

    txns = db.query(Transaction).filter_by(batch_id=batch_id).all()
    if not txns:
        return {
            "total_revenue_at_risk": 0.0,
            "revenue_recovered": 0.0,
            "recovery_rate_percent": 0.0,
            "outcomes_by_failure_reason": {},
            "outcomes_by_action": {},
            "exceptions_count": 0,
            "exceptions_list": [],
            "average_time_to_first_attempt_seconds": 0.0
        }

    total_revenue = sum(t.amount for t in txns)
    
    actions = db.query(Action).join(Transaction, Action.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()
    
    recovered_txns = set()
    for act in actions:
        if act.status == "success":
            recovered_txns.add(act.transaction_id)
            
    revenue_recovered = sum(t.amount for t in txns if t.transaction_id in recovered_txns)
    recovery_rate = (revenue_recovered / total_revenue * 100) if total_revenue > 0 else 0.0
    
    outcomes_by_reason = {}
    for t in txns:
        reason = t.failure_reason or "unknown"
        if reason not in outcomes_by_reason:
            outcomes_by_reason[reason] = {"total": 0, "recovered": 0}
        outcomes_by_reason[reason]["total"] += 1
        if t.transaction_id in recovered_txns:
            outcomes_by_reason[reason]["recovered"] += 1
            
    outcomes_by_act = {}
    for act in actions:
        if act.action not in outcomes_by_act:
            outcomes_by_act[act.action] = {"count": 0, "successes": 0}
        outcomes_by_act[act.action]["count"] += 1
        if act.status == "success":
            outcomes_by_act[act.action]["successes"] += 1
            
    # Exceptions: records that hit escalate_human due to guardrail block, or exhausted retries without recovery
    decisions = db.query(Decision).join(Transaction, Decision.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()
    dec_map = {d.transaction_id: d for d in decisions}
    exceptions_list = []
    for act in actions:
        is_guardrail_block = dec_map.get(act.transaction_id) and dec_map[act.transaction_id].guardrail_status == "blocked"
        if (act.action == "escalate_human" and is_guardrail_block) or (act.action == "smart_retry" and act.status == "failed"):
            exceptions_list.append({
                "transaction_id": act.transaction_id,
                "action": act.action,
                "detail": act.detail
            })
            
    # Average time to first attempt in seconds
    times = []
    for act in actions:
        if act.timestamp and br.started_at:
            delta = (act.timestamp.replace(tzinfo=None) - br.started_at.replace(tzinfo=None)).total_seconds()
            if delta >= 0:
                times.append(delta)
                
    avg_time = sum(times) / len(times) if times else 0.0
    
    # Guardrail blocks
    decisions = db.query(Decision).join(Transaction, Decision.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()
    guardrail_blocks = {
        "max_attempts": 0,
        "cooldown": 0,
        "opt_out": 0
    }
    for d in decisions:
        if d.guardrail_status == "blocked":
            reason = str(d.reason_string).lower()
            if "max" in reason and "attempts" in reason:
                guardrail_blocks["max_attempts"] += 1
            elif "cooldown" in reason:
                guardrail_blocks["cooldown"] += 1
            elif "opt" in reason or "cancelled" in reason:
                guardrail_blocks["opt_out"] += 1
    
    outcomes_by_method = {}
    for t in txns:
        method = t.payment_method or "unknown"
        if method not in outcomes_by_method:
            outcomes_by_method[method] = {"total_revenue": 0.0, "recovered_revenue": 0.0, "total_count": 0, "recovered_count": 0}
        outcomes_by_method[method]["total_revenue"] += t.amount
        outcomes_by_method[method]["total_count"] += 1
        if t.transaction_id in recovered_txns:
            outcomes_by_method[method]["recovered_revenue"] += t.amount
            outcomes_by_method[method]["recovered_count"] += 1
            
    for method, stats in outcomes_by_method.items():
        stats["recovery_rate_percent"] = round((stats["recovered_revenue"] / stats["total_revenue"] * 100), 2) if stats["total_revenue"] > 0 else 0.0
    
    return {
        "total_revenue_at_risk": total_revenue,
        "revenue_recovered": revenue_recovered,
        "recovery_rate_percent": round(recovery_rate, 2),
        "naive_revenue_recovered": br.naive_recovered_amount,
        "naive_recovery_rate_percent": round((br.naive_recovered_amount / total_revenue * 100), 2) if total_revenue > 0 else 0.0,
        "customer_friction_score": round(br.customer_friction_score, 2),
        "outcomes_by_failure_reason": outcomes_by_reason,
        "outcomes_by_action": outcomes_by_act,
        "outcomes_by_payment_method": outcomes_by_method,
        "exceptions_count": len(exceptions_list),
        "exceptions_list": exceptions_list,
        "guardrail_blocks": guardrail_blocks,
        "average_time_to_first_attempt_seconds": round(avg_time, 4)
    }
