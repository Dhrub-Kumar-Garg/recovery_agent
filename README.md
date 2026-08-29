# AI Recovery Agent

## The Pitch
The AI Recovery Agent is a next-generation orchestration engine that automatically recovers failed payments without blindly hammering payment gateways. By using an AI-driven diagnosis model to pinpoint the root cause of a failure (e.g., insufficient funds vs. invalid token) and a deterministic policy engine mapped to actionable recovery strategies (Smart Retries, Payment Links, Reminder Nudges), it intercepts failures in real-time. Paired with robust guardrails that enforce compliance, cool-downs, and opt-outs, the agent maximizes revenue recovery while minimizing customer friction and gateway costs.

## Architecture

```text
┌─────────────────┐       ┌────────────────────┐       ┌──────────────────┐
│   FastAPI Web   │       │  asyncio.Queue     │       │ Background Worker│
│  Orchestration  │ ────> │  (Decoupled Jobs)  │ ────> │ (Thread Isolated)│
└─────────────────┘       └────────────────────┘       └──────────────────┘
        │                                                        │
        │ (WebSocket Updates)                                    │ (Writes)
        ▼                                                        ▼
┌─────────────────┐       ┌────────────────────┐       ┌──────────────────┐
│ Next.js Next 14 │       │  Diagnosis Engine  │       │  SQLite Database │
│ Command Center  │       │ + Policy & Guards  │       │  (Audit Trail)   │
└─────────────────┘       └────────────────────┘       └──────────────────┘
```

## Setup Instructions

### Backend (FastAPI + AI Engine)
```bash
cd backend
python -m venv venv
venv\Scripts\activate  # Or `source venv/bin/activate` on Mac/Linux
pip install -r requirements.txt

# Start the server (runs on http://localhost:8000)
python -m uvicorn app.main:app --reload
```

### Frontend (Next.js Command Center)
```bash
cd frontend
npm install

# Start the dashboard (runs on http://localhost:3000)
npm run dev
```

## How to Trigger a Demo Batch
1. Open the Recovery Command Center at `http://localhost:3000`.
2. Ensure the backend is running.
3. Click the **"Run Batch (200 records)"** button in the Topbar.
4. Watch the Overview funnel update in real-time via WebSockets as the batch is processed through the Diagnosis, Policy, and Guardrail engines!

## Demo Results
During our load testing and simulation, a typical 200-record failed-transaction batch yields the following results:
* **Recovery Rate:** ~74% 
* **Revenue Recovered:** ₹132,500+
* **Exceptions Handled:** ~14 (appropriately blocked by guardrails or escalated to humans)
* **Performance:** Handled 200 concurrent user requests under extreme load testing without event loop starvation (0% failure rate).

## Documentation Links
* [Diagnosis Engine Evaluation](docs/diagnosis_eval_report.md)
* [Recovery Policy & Guardrails](docs/recovery_policy.md)
* [2 AM Failure: Load Test Report](docs/2am_failure.md)
