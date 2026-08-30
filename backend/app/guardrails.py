from datetime import datetime

def enforce_guardrails(proposed_action: str, proposed_reason: str, context: dict) -> tuple[str, str]:
    """
    Enforces compliance and hard bounds on recovery actions.
    Returns (final_action, log_reason_string).
    """
    opt_out = context.get("opt_out", False)
    failure_reason = context.get("failure_reason", "")
    attempt_number = context.get("attempt_number", 1)
    consecutive_failures = context.get("consecutive_failures", attempt_number - 1)
    last_attempt_time = context.get("last_attempt_time")
    confidence = context.get("confidence", 1.0)
    max_retries = context.get("max_retries", 3)
    cooldown_hours = context.get("cooldown_hours", 24)

    # 0. Confidence gate -> escalate_human
    if confidence < 0.40:
        return ("escalate_human", f"Blocked by guardrail: Diagnosis confidence ({confidence:.2f}) below 0.40 threshold.")

    # 1. Opt-out and Cancellations -> permanent stop (no_action)
    if opt_out or failure_reason == "customer_cancelled":
        return ("no_action", "Blocked by guardrail: Customer opted out or cancelled.")

    # 2. Max attempts -> escalate_human
    if attempt_number > max_retries or consecutive_failures >= max_retries:
        return ("escalate_human", f"Blocked by guardrail: Max {max_retries} recovery attempts reached.")

    # 3. Minimum cooldown
    if last_attempt_time:
        if isinstance(last_attempt_time, str):
            try:
                last_dt = datetime.fromisoformat(last_attempt_time)
            except ValueError:
                last_dt = None
        else:
            last_dt = last_attempt_time
            
        if last_dt:
            current_time = context.get("current_time", datetime.now())
            if isinstance(current_time, str):
                try:
                    current_time = datetime.fromisoformat(current_time)
                except ValueError:
                    current_time = datetime.now()
                    
            delta = current_time - last_dt
            if delta.total_seconds() < cooldown_hours * 3600:
                return ("no_action", f"Blocked by guardrail: Minimum {cooldown_hours}-hour cooldown violated.")

    # 4. Safe to proceed
    return (proposed_action, proposed_reason)
