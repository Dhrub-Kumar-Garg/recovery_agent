# Recovery Policy Mapping

This document outlines the decision matrix used by the AI Revenue Recovery Agent to determine the appropriate intervention for a failed payment.

| Failure Reason | Attempt Number | Recommended Action | Plain-Language Rationale |
|---|---|---|---|
| `insufficient_balance` | 1 | `smart_retry` | Attempt 1 failed due to low balance, wait for salary period (day 1-5). |
| `insufficient_balance` | 2 | `reminder_nudge` | Send soft SMS/email reminder before the next automated attempt. |
| `insufficient_balance` | >= 3 | `payment_link` | Persistent insufficient balance, prompt customer for an alternate payment method. |
| `card_expired` | Any | `payment_link` | Card is expired. Need them to pay via link and update card details. |
| `card_blocked` | Any | `payment_link` | Card is blocked, fallback to payment link with alternative methods. |
| `mandate_expired` | Any | `mandate_reauth` | Mandate is expired, requires customer re-authorization. |
| `bank_technical_decline` | < 3 | `smart_retry` | Transient bank issue, simple retry will likely succeed. |
| `bank_technical_decline` | >= 3 | `escalate_human` | Persistent technical decline, suggests deeper integration issue. |
| `network_timeout` | < 3 | `smart_retry` | Network timeout, immediate retry is safe. |
| `network_timeout` | >= 3 | `escalate_human` | Repeated network issues suggest a deeper integration error. |
| `customer_cancelled` | Any | `no_action` | Customer opted out. Do not harass. |
| *Unknown/Other* | Any | `escalate_human` | Unknown reason, needs manual review. |
