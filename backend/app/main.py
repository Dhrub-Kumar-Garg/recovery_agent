import os
import sys
import uuid
import asyncio
from typing import List
from datetime import datetime, timezone
from fastapi import FastAPI, BackgroundTasks, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from anyio import to_thread

# Ensure we can import app modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.database import SessionLocal, Base, engine
from app.db.models import BatchRun, Transaction, Diagnosis, Decision, Action
from app.batch_runner import process_batch_in_process, simulate_batch
from app.metrics import compute_batch_metrics
from app.executors import SUPPORT_QUEUE

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Recovery Agent Orchestration API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, List[WebSocket]] = {}

    async def connect(self, ws: WebSocket, batch_id: str):
        await ws.accept()
        if batch_id not in self.active_connections:
            self.active_connections[batch_id] = []
        self.active_connections[batch_id].append(ws)

    def disconnect(self, ws: WebSocket, batch_id: str):
        if batch_id in self.active_connections:
            try:
                self.active_connections[batch_id].remove(ws)
            except ValueError:
                pass

    async def broadcast(self, batch_id: str, message: dict):
        if batch_id in self.active_connections:
            for connection in self.active_connections[batch_id]:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass

manager = ConnectionManager()
batch_queue = asyncio.Queue()

async def batch_queue_worker():
    while True:
        batch_id, count, max_retries, cooldown_hours = await batch_queue.get()
        try:
            await to_thread.run_sync(process_batch_in_process, batch_id, count, max_retries, cooldown_hours, manager)
        except Exception as e:
            print(f"Batch failed: {e}")
        finally:
            batch_queue.task_done()

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(batch_queue_worker())

@app.get("/batch/simulate")
async def get_batch_simulation(max_retries: int = 3, cooldown_hours: int = 24):
    """Instantly calculates the projected revenue and friction score based on policy sliders."""
    return simulate_batch(max_retries, cooldown_hours)

@app.get("/support/queue")
async def get_support_queue():
    """Returns the human escalation queue with Promise-to-Pay trackers."""
    return {"queue": SUPPORT_QUEUE}

@app.post("/batch/run")
async def start_batch(count: int = 200, max_retries: int = 3, cooldown_hours: int = 24, db: Session = Depends(get_db)):
    batch_id = f"batch_{uuid.uuid4().hex[:8]}"
    br = BatchRun(batch_id=batch_id, total_records=count, status="running")
    db.add(br)
    db.commit()
    
    await batch_queue.put((batch_id, count, max_retries, cooldown_hours))
    return {"batch_id": batch_id, "status": "running", "target_count": count}

@app.get("/batch/{batch_id}/status")
async def get_batch_status(batch_id: str, db: Session = Depends(get_db)):
    br = db.query(BatchRun).filter_by(batch_id=batch_id).first()
    if not br:
        raise HTTPException(status_code=404, detail="Batch not found")
        
    # Get current processed count
    processed = db.query(Transaction).filter_by(batch_id=batch_id).count()
    
    return {
        "batch_id": br.batch_id,
        "status": br.status,
        "started_at": br.started_at,
        "finished_at": br.finished_at,
        "total_records": br.total_records,
        "processed_records": processed,
        "recovered_count": br.recovered_count,
        "exceptions_count": br.exceptions_count
    }

@app.get("/batch/{batch_id}/results")
async def get_batch_results(batch_id: str, db: Session = Depends(get_db)):
    txns = db.query(Transaction).filter_by(batch_id=batch_id).all()
    results = []
    for t in txns:
        act = db.query(Action).filter_by(transaction_id=t.transaction_id).order_by(Action.id.desc()).first()
        results.append({
            "transaction_id": t.transaction_id,
            "failure_reason": t.failure_reason,
            "action": act.action if act else None,
            "status": act.status if act else None
        })
    return {"batch_id": batch_id, "results": results}

@app.get("/batches")
async def get_batches(db: Session = Depends(get_db)):
    batches = db.query(BatchRun).order_by(BatchRun.started_at.desc()).all()
    return {"batches": [{"batch_id": b.batch_id, "status": b.status, "started_at": b.started_at} for b in batches]}

@app.get("/batch/{batch_id}/metrics")
async def get_metrics(batch_id: str, db: Session = Depends(get_db)):
    metrics = compute_batch_metrics(batch_id, db)
    if not metrics:
        raise HTTPException(status_code=404, detail="Batch not found")
    return metrics

@app.get("/transaction/{id}/audit-trail")
async def get_audit_trail(id: str, db: Session = Depends(get_db)):
    txn = db.query(Transaction).filter_by(transaction_id=id).first()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
        
    diag = db.query(Diagnosis).filter_by(transaction_id=id).all()
    decisions = db.query(Decision).filter_by(transaction_id=id).all()
    actions = db.query(Action).filter_by(transaction_id=id).all()
    
    # Generate LLM Narrative (Mocked sophisticated template for reliability in demo)
    llm_narrative = "Insufficient data to generate reasoning."
    if diag and decisions:
        d = diag[0]
        dec = decisions[0]
        action_map = {
            "smart_retry": "Retried via smart routing",
            "payment_link": "Dispatched a payment link",
            "reminder_nudge": "Sent a reminder nudge",
            "mandate_reauth": "Triggered mandate re-auth",
            "escalate_human": "Escalated to human review",
            "no_action": "Halted automated recovery"
        }
        action_str = action_map.get(dec.action, f"Executed {dec.action}")
        conf_str = f"high confidence ({int(d.confidence*100)}%)" if d.confidence >= 0.8 else f"low confidence ({int(d.confidence*100)}%)"
        reasoning_map = {
            "insufficient_funds": "because the account had insufficient funds.",
            "invalid_token": "due to an expired or invalid token.",
            "gateway_timeout": "because the upstream bank gateway timed out.",
            "customer_cancelled": "since the customer explicitly cancelled the mandate."
        }
        reason_str = reasoning_map.get(d.predicted_reason, f"due to {d.predicted_reason}.")
        
        # Add guardrail context if blocked
        if dec.guardrail_status == "blocked":
            llm_narrative = f"{action_str} {reason_str} However, this was blocked by guardrails: {dec.reason_string.split(':')[1].strip() if ':' in dec.reason_string else dec.reason_string}"
        else:
            llm_narrative = f"{action_str} with {conf_str} {reason_str}"
    
    return {
        "transaction": {
            "id": txn.transaction_id,
            "amount": txn.amount,
            "status": txn.status
        },
        "llm_narrative": llm_narrative,
        "diagnoses": [{"predicted": d.predicted_reason, "confidence": d.confidence, "evidence": d.evidence} for d in diag],
        "decisions": [{"action": d.action, "reason": d.reason_string, "guardrail": d.guardrail_status} for d in decisions],
        "actions": [{"action": a.action, "status": a.status, "detail": a.detail} for a in actions]
    }

@app.websocket("/ws/batch/{batch_id}")
async def websocket_endpoint(websocket: WebSocket, batch_id: str):
    await manager.connect(websocket, batch_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, batch_id)
