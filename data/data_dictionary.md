# Data Dictionary: Synthetic Recurring Payment Dataset

This dataset contains synthetic transaction records representing recurring subscription payments. It is intended for training and testing an AI Revenue Recovery Agent.

## Fields

| Column | Type | Description |
|---|---|---|
| `transaction_id` | String | A unique identifier for the payment transaction (e.g., `txn_a1b2c3d4e5f6`). |
| `customer_id` | String | A unique identifier for the customer (e.g., `cust_1a2b3c4d`). |
| `subscription_id` | String | A unique identifier for the subscription mandate (e.g., `sub_z9y8x7w6v5`). |
| `amount` | Integer | The transaction amount in integers (e.g., `499`, `999`). |
| `currency` | String | The currency code, fixed to `INR`. |
| `payment_method` | String | The method used for the recurring payment. Values: `upi_autopay`, `saved_card`. |
| `scheduled_date` | Date (YYYY-MM-DD) | The date the payment was scheduled to execute. |
| `attempt_number` | Integer | The attempt number for this specific billing cycle (e.g., `1`, `2`, `3`). |
| `status` | String | The outcome of the transaction. Values: `success`, `failed`. |
| `failure_reason` | String | The root cause of failure (only populated if `status` is `failed`). Hidden in the `test.csv` dataset. |

### Failure Reasons
The `failure_reason` column contains one of the following values, distributed probabilistically:
- `insufficient_balance`: Customer does not have enough funds. (Most common, clustered around month start/end)
- `bank_technical_decline`: The issuing bank declined the transaction due to downtime. (Very common)
- `card_expired`: The saved card on file has expired.
- `card_blocked`: The saved card has been blocked or restricted.
- `mandate_expired`: The UPI mandate has expired or exceeded its maximum amount limit.
- `network_timeout`: The payment network timed out during the transaction.
- `customer_cancelled`: The customer manually revoked the mandate before the charge. (Rarest)
