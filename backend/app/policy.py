def policy_insufficient_balance(attempt_number: int) -> tuple[str, str]:
    if attempt_number == 1:
        return ("smart_retry", "insufficient_balance on attempt 1 -> smart_retry, timed after typical payday.")
    elif attempt_number == 2:
        return ("reminder_nudge", "insufficient_balance on attempt 2 -> reminder_nudge, sending soft SMS/email reminder.")
    else:
        return ("payment_link", f"insufficient_balance on attempt {attempt_number} -> payment_link, prompt for alternate payment method.")

def policy_card_issues(failure_reason: str, attempt_number: int) -> tuple[str, str]:
    # Both card_expired and card_blocked usually require a different card.
    return ("payment_link", f"{failure_reason} on attempt {attempt_number} -> payment_link, requires customer to update card details.")

def policy_mandate_issues(attempt_number: int) -> tuple[str, str]:
    return ("mandate_reauth", f"mandate_expired on attempt {attempt_number} -> mandate_reauth, request customer to re-authorize.")

def policy_technical_issues(failure_reason: str, attempt_number: int) -> tuple[str, str]:
    if attempt_number < 3:
        return ("smart_retry", f"{failure_reason} on attempt {attempt_number} -> smart_retry, likely a transient issue.")
    else:
        return ("escalate_human", f"{failure_reason} on attempt {attempt_number} -> escalate_human, repeated errors suggest integration or deeper issue.")

def policy_customer_cancelled(attempt_number: int) -> tuple[str, str]:
    return ("no_action", f"customer_cancelled on attempt {attempt_number} -> no_action, do not harass opted-out customer.")

def determine_recovery_action(failure_reason: str, attempt_number: int) -> tuple[str, str]:
    """
    Given a diagnosed failure_reason and attempt_number, return one recovery action
    along with a plain-language reason string suitable for an audit trail.
    """
    if failure_reason == "insufficient_balance":
        return policy_insufficient_balance(attempt_number)
        
    elif failure_reason in ["card_expired", "card_blocked"]:
        return policy_card_issues(failure_reason, attempt_number)
        
    elif failure_reason == "mandate_expired":
        return policy_mandate_issues(attempt_number)
        
    elif failure_reason in ["bank_technical_decline", "network_timeout"]:
        return policy_technical_issues(failure_reason, attempt_number)
        
    elif failure_reason == "customer_cancelled":
        return policy_customer_cancelled(attempt_number)
        
    else:
        # Fallback for unknown reasons
        return ("escalate_human", f"unknown reason ({failure_reason}) on attempt {attempt_number} -> escalate_human, requires manual review.")
