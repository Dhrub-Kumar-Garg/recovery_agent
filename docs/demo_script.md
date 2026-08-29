# Demo Script: AI Recovery Agent (5 Minutes)

## 1. The Problem (0:00 - 0:15)
"Failed payments bleed massive revenue, but blindly retrying every failure gets merchants blocked by gateways and pisses off customers. Today, we're demonstrating the AI Recovery Agent: a system that intercepts failed transactions, intelligently diagnoses the root cause, and applies deterministic recovery strategies safely."

## 2. Triggering a Live Batch (0:15 - 1:00)
*(Screen: Recovery Command Center - Overview Page)*
"We're looking at our dark-themed Command Center. Let's trigger a live batch of 200 failed transactions that just came in."
*(Action: Click 'Run Batch (200 records)' in the Topbar)*
"As the batch kicks off, the engine evaluates each failure in real-time without requiring human intervention."

## 3. Real-Time Funnel & Revenue Ticker (1:00 - 2:00)
*(Screen: Overview Page)*
"Notice the funnel lighting up. We're tracking the journey from Detected -> Diagnosed -> Intervention Chosen -> Action Executed -> Recovered. 
Over here, our 'Revenue Recovered' ticker is pushing past ₹130,000 live. This isn't polled data; this is streaming directly from our FastAPI backend via WebSockets, ensuring operations teams have split-second visibility into revenue recovery."

## 4. Audit Trail Deep-Dive (2:00 - 3:30)
*(Screen: Live Feed Page)*
"Accountability is critical. Let's dive into the Live Feed."
*(Action: Navigate to Live Feed, click on a specific transaction row)*
"Here is the full Audit Trail timeline for a single transaction. 
1. **Diagnosis**: Our AI models detected an 'insufficient funds' pattern with 92% confidence based on transaction metadata.
2. **Policy Decision**: The deterministic policy engine selected a 'Reminder Nudge' rather than an immediate re-auth.
3. **Guardrail Check**: The transaction passed our compliance guardrails because the user hasn't opted out.
4. **Execution**: The nudge was successfully executed.
Every single action is mathematically explainable to regulators and merchants."

## 5. Compliance Panel (3:30 - 4:15)
*(Screen: Compliance Page)*
"Speaking of guardrails, let's look at the Compliance panel."
*(Action: Navigate to Compliance)*
"This view proves our guardrails actually fire. You can see the live counters showing how many actions were blocked in this batch. Whether it's a maximum attempt limit, a mandatory cool-down period, or a user opt-out, the agent physically cannot violate policy."

## 6. The 2 AM Failure Story (4:15 - 4:45)
"During extreme stress testing, we hit a wall. Firing 200 concurrent users at the backend caused our synchronous SQLite database writes to lock up all background threads, starving the Uvicorn event loop and triggering OS-level connection refusals. 
We fixed it by decoupling the background jobs via an `asyncio.Queue` and isolating the database writes to a single thread. Now, the system scales flawlessly under pressure without dropping a single WebSocket connection."

## 7. The Close (4:45 - 5:00)
*(Screen: Overview Page)*
"In this single batch, we safely achieved a **~74% recovery rate** and instantly restored over **₹132,000** in revenue—all while remaining 100% compliant. That is the power of the AI Recovery Agent. Thank you."
