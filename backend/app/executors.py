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

def execute_smart_retry(record: dict, success_prob: float = 0.55) -> dict:
    """Stubbed Razorpay retry — best for transient failures like bank_technical_decline."""
    is_success = random.random() < success_prob
    status = "success" if is_success else "failed"
    detail = f"Mocked Razorpay retry for txn {record.get('transaction_id')} resulted in {status}."
    return _get_base_result("smart_retry", status, detail)

def execute_payment_link(record: dict) -> dict:
    """Simulates sending a payment link and the customer completing payment.
    In production, this would be async (webhook callback when customer pays).
    For demo: ~70% of customers who receive a payment link end up paying."""
    link = f"https://rzp.io/mock/{uuid.uuid4().hex[:8]}"
    customer_paid = random.random() < 0.70

    if rzp_client:
        try:
            amount_paise = int(float(record.get('amount', 100)) * 100)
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
                "notify": {"sms": True, "email": True},
                "reminder_enable": True
            }
            response = rzp_client.payment_link.create(payload)
            link = response.get('short_url', link)
        except Exception as e:
            print(f"Razorpay API Error, falling back to mock: {e}")

    msg = f"SMS: Aapka Rs.{record.get('amount', 'amount')} ka payment fail ho gaya. Link: {link}"
    print(f"[LOG] {msg}")

    if customer_paid:
        return _get_base_result("payment_link", "success", f"Customer paid via link {link}. {msg}")
    else:
        return _get_base_result("payment_link", "sent", f"Link sent, awaiting customer action. {msg}")

def execute_mandate_reauth(record: dict) -> dict:
    """Simulates sending a mandate re-auth link and customer re-authorizing.
    ~60% of customers re-authorize their mandate when prompted."""
    link = f"https://rzp.io/reauth/{uuid.uuid4().hex[:8]}"
    customer_reauthed = random.random() < 0.60

    if customer_reauthed:
        return _get_base_result("mandate_reauth", "success", f"Customer re-authorized mandate via {link}.")
    else:
        return _get_base_result("mandate_reauth", "sent", f"Re-auth link sent ({link}), awaiting customer action.")

def execute_reminder_nudge(record: dict) -> dict:
    """Simulates sending a reminder nudge SMS.
    ~45% of customers pay after receiving a reminder."""
    msg = f"SMS: Hello! Aapka Rs.{record.get('amount', 'amount')} ka due abhi pending hai. Kripya time par pay karein."
    print(f"[LOG] {msg}")
    customer_paid = random.random() < 0.45

    if customer_paid:
        return _get_base_result("reminder_nudge", "success", f"Customer paid after nudge. {msg}")
    else:
        return _get_base_result("reminder_nudge", "sent", f"Nudge sent, no action yet. {msg}")

def execute_escalate_human(record: dict) -> dict:
    """Writes a record to a support_queue (mocked as in-memory list).
    Human agents resolve ~25% of escalated cases."""
    ticket_id = f"TICKET_{uuid.uuid4().hex[:6].upper()}"
    queue_entry = {
        "ticket_id": ticket_id,
        "customer_id": record.get("customer_id"),
        "transaction_id": record.get("transaction_id"),
        "created_at": datetime.now().isoformat()
    }
    SUPPORT_QUEUE.append(queue_entry)
    
    human_resolved = random.random() < 0.25
    if human_resolved:
        return _get_base_result("escalate_human", "success", f"Human agent resolved case {ticket_id}.")
    else:
        return _get_base_result("escalate_human", "escalated", f"Escalated to human support queue with ticket ID {ticket_id}.")
