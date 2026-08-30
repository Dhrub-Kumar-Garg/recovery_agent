# "The 2AM Failure" - Reliability & Incident Response

When building an AI agent that handles real money and touches customers, the most critical question a judge (or a CTO) will ask is: **"What happens if this system breaks at 2 AM while everyone is asleep?"**

We engineered the Recovery Agent to "fail safe" across three major dimensions:

## 1. What if the AI goes rogue? (The Guardrail Circuit Breaker)
If the AI encounters an unprecedented failure reason and misdiagnoses it, or if it decides to aggressively spam a customer, the system will **not** execute it.
*   **The Defense:** The `guardrails.py` module sits *between* the AI Policy Engine and the Executor. It evaluates the AI's proposed action against hard-coded, deterministic business rules (Max Retries = 3, Cooldown = 24 hours, Opt-out = True).
*   **Result:** The AI's decision is intercepted and blocked. The system logs a Guardrail Violation (visible on the Compliance Dashboard) and downgrades the action to a safe state (No Action).

## 2. What if external APIs crash? (Graceful Degradation)
If Razorpay goes down, or if the LLM provider (Groq/Llama-3) starts throwing 500 errors or rate limits:
*   **The Defense:** All external calls are wrapped in `try/except` blocks with safe fallbacks. If Razorpay is unreachable, `execute_payment_link()` degrades to queuing the SMS payload locally. If Groq goes down, the `Audit Trail` falls back to a deterministic string (`"Insufficient data to generate reasoning."`) instead of breaking the frontend.
*   **Result:** The pipeline continues to process the batch, logging the external failures to the Exceptions Queue without crashing the main thread.

## 3. What if the data is corrupt or unknown? (Human-in-the-Loop)
If a completely undocumented error code is returned by a bank (e.g., `ERR_GALAXY_55`):
*   **The Defense:** The AI's confidence score will drop below the safe threshold (40%). 
*   **Result:** The guardrails intercept low-confidence predictions and forcefully route the transaction to the **Escalation Queue**. The system halts automation and waits for a human operator to review the ticket on the `/ops` dashboard the next morning.

## 4. What if the worker process crashes mid-batch? (ACID Database)
*   **The Defense:** Transactions are tracked in a SQLite/Postgres relational database using SQLAlchemy. `batch_runner.py` commits database rows atomically. 
*   **Result:** If the server loses power, no transaction is left in an intermediate "half-recovered" state. On reboot, the ops team can simply re-run the batch, and the system's idempotency ensures no customer is double-charged.
