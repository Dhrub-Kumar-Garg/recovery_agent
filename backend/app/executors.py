import os
import uuid
import random
from datetime import datetime

# Mocked database table for human escalations
SUPPORT_QUEUE = []

# Initialize Razorpay Client
rzp_key = os.getenv("RAZORPAY_KEY_ID")
rzp_secret = os.getenv("RAZORPAY_KEY_SECRET")
rzp_client = None
if rzp_key and rzp_secret:
    import razorpay
    rzp_client = razorpay.Client(auth=(rzp_key, rzp_secret))

def _get_base_result(action: str, status: str, detail: str) -> dict:
    return {
        "action": action,
        "status": status,
        "timestamp": datetime.now().isoformat(),
        "simulated": True,
        "detail": detail
    }

def execute_smart_retry(record: dict, success_prob: float = 0.5) -> dict:
    """Stubbed Razorpay retry function."""
    is_success = random.random() < success_prob
    status = "success" if is_success else "failed"
    detail = f"Mocked Razorpay retry for txn {record.get('transaction_id')} resulted in {status}."
    return _get_base_result("smart_retry", status, detail)

def execute_payment_link(record: dict) -> dict:
    """Creates a real Razorpay payment link if keys exist, else prints/logs a simulated SMS payload."""
    if rzp_client:
        try:
            # Create actual Razorpay payment link
            amount_paise = int(float(record.get('amount', 100)) * 100) # Razorpay amount is in paise
            payload = {
                "amount": amount_paise,
                "currency": "INR",
                "accept_partial": False,
                "description": "Recovery Payment",
                "reference_id": f"rec_{record.get('transaction_id')}_{uuid.uuid4().hex[:4]}",
                "customer": {
                    "contact": "+919999999999",
                    "email": "customer@example.com"
                },
                "notify": {
                    "sms": True,
                    "email": True
                },
                "reminder_enable": True
            }
            response = rzp_client.payment_link.create(payload)
            link = response.get('short_url')
            msg = f"SMS Payload: Aapka ₹{record.get('amount', 'amount')} ka payment fail ho gaya. Kripya is link se pay karein: {link}"
            print(f"[LOG] REAL PAYMENT LINK GENERATED: {msg}")
            return _get_base_result("payment_link", "sent", f"Created REAL Razorpay link: {link}")
        except Exception as e:
            print(f"Razorpay API Error, falling back to mock: {e}")

    link = f"https://rzp.io/mock/{uuid.uuid4().hex[:8]}"
    msg = f"SMS Payload: Aapka ₹{record.get('amount', 'amount')} ka payment fail ho gaya. Kripya is link se pay karein: {link}"
    print(f"[LOG] {msg}")
    return _get_base_result("payment_link", "sent", msg)

def execute_mandate_reauth(record: dict) -> dict:
    """Returns a simulated re-auth link."""
    link = f"https://rzp.io/reauth/{uuid.uuid4().hex[:8]}"
    detail = f"Generated mandate re-auth link: {link}"
    return _get_base_result("mandate_reauth", "generated", detail)

def execute_reminder_nudge(record: dict) -> dict:
    """Prints/logs a simulated SMS payload with a reminder."""
    msg = f"SMS Payload: Hello! Aapka ₹{record.get('amount', 'amount')} ka due abhi pending hai. Kripya time par pay karein."
    print(f"[LOG] {msg}")
    return _get_base_result("reminder_nudge", "sent", msg)

def execute_escalate_human(record: dict) -> dict:
    """Writes a record to a support_queue (mocked as in-memory list)."""
    ticket_id = f"TICKET_{uuid.uuid4().hex[:6].upper()}"
    queue_entry = {
        "ticket_id": ticket_id,
        "customer_id": record.get("customer_id"),
        "transaction_id": record.get("transaction_id"),
        "created_at": datetime.now().isoformat()
    }
    SUPPORT_QUEUE.append(queue_entry)
    detail = f"Escalated to human support queue with ticket ID {ticket_id}."
    return _get_base_result("escalate_human", "escalated", detail)
