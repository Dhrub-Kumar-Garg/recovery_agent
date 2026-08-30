import os
import sys
import uuid
import asyncio
import random
import time
from typing import List
from datetime import datetime, timezone
from fastapi import FastAPI, BackgroundTasks, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from anyio import to_thread
from dotenv import load_dotenv

# Load env vars
load_dotenv()

try:
    from groq import AsyncGroq
    groq_client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY")) if os.getenv("GROQ_API_KEY") else None
except ImportError:
    groq_client = None

# Ensure we can import app modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.database import SessionLocal, Base, engine
from app.db.models import BatchRun, Transaction, Diagnosis, Decision, Action
from app.batch_runner import process_batch_in_process, simulate_batch, process_single_live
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

# Live mode state
live_mode_tasks: dict[str, asyncio.Task] = {}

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
    return await to_thread.run_sync(simulate_batch, max_retries, cooldown_hours)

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

@app.post("/webhook/live-start")
async def start_live_mode(max_retries: int = 3, cooldown_hours: int = 24, db: Session = Depends(get_db)):
    """Start live mode — drips one transaction every 1-2 seconds."""
    batch_id = f"live_{uuid.uuid4().hex[:8]}"
    br = BatchRun(batch_id=batch_id, total_records=9999, status="running")
    db.add(br)
    db.commit()

    async def live_drip():
        while True:
            try:
                await to_thread.run_sync(process_single_live, batch_id, max_retries, cooldown_hours, manager)
            except Exception as e:
                print(f"Live drip error: {e}")
            await asyncio.sleep(random.uniform(0.8, 2.0))

    task = asyncio.create_task(live_drip())
    live_mode_tasks[batch_id] = task
    return {"batch_id": batch_id, "status": "live", "message": "Live mode started"}

@app.post("/webhook/live-stop")
async def stop_live_mode(batch_id: str, db: Session = Depends(get_db)):
    """Stop live mode for a given batch."""
    task = live_mode_tasks.pop(batch_id, None)
    if task:
        task.cancel()
    db.query(BatchRun).filter_by(batch_id=batch_id).update({"status": "completed", "finished_at": datetime.now(timezone.utc)})
    db.commit()
    return {"batch_id": batch_id, "status": "stopped"}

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

@app.get("/batch/{batch_id}/heatmap")
async def get_heatmap(batch_id: str, db: Session = Depends(get_db)):
    """Cross-tabulates payment_method × failure_reason → recovery rate."""
    txns = db.query(Transaction).filter_by(batch_id=batch_id).all()
    actions = db.query(Action).join(Transaction, Action.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()
    
    recovered_txns = set()
    for act in actions:
        if act.status == "success":
            recovered_txns.add(act.transaction_id)
    
    matrix: dict = {}
    methods_set = set()
    reasons_set = set()
    
    for t in txns:
        method = t.payment_method or "unknown"
        reason = t.failure_reason or "unknown"
        methods_set.add(method)
        reasons_set.add(reason)
        key = f"{method}|{reason}"
        if key not in matrix:
            matrix[key] = {"total": 0, "recovered": 0}
        matrix[key]["total"] += 1
        if t.transaction_id in recovered_txns:
            matrix[key]["recovered"] += 1
    
    cells = []
    for key, val in matrix.items():
        method, reason = key.split("|")
        rate = round((val["recovered"] / val["total"] * 100), 1) if val["total"] > 0 else 0
        cells.append({
            "payment_method": method,
            "failure_reason": reason,
            "total": val["total"],
            "recovered": val["recovered"],
            "recovery_rate": rate
        })
    
    return {
        "methods": sorted(list(methods_set)),
        "reasons": sorted(list(reasons_set)),
        "cells": cells
    }

@app.get("/batch/{batch_id}/export")
async def export_batch_csv(batch_id: str, db: Session = Depends(get_db)):
    """Export full batch results as downloadable CSV."""
    from fastapi.responses import StreamingResponse
    import io, csv as csv_mod
    
    txns = db.query(Transaction).filter_by(batch_id=batch_id).all()
    diagnoses = {d.transaction_id: d for d in db.query(Diagnosis).join(Transaction, Diagnosis.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()}
    decisions = {d.transaction_id: d for d in db.query(Decision).join(Transaction, Decision.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()}
    actions_map = {a.transaction_id: a for a in db.query(Action).join(Transaction, Action.transaction_id == Transaction.transaction_id).filter(Transaction.batch_id == batch_id).all()}
    
    output = io.StringIO()
    writer = csv_mod.writer(output)
    writer.writerow(["transaction_id", "customer_id", "amount", "payment_method", "failure_reason", "diagnosis_confidence", "action", "guardrail_status", "outcome"])
    
    for t in txns:
        diag = diagnoses.get(t.transaction_id)
        dec = decisions.get(t.transaction_id)
        act = actions_map.get(t.transaction_id)
        writer.writerow([
            t.transaction_id,
            t.customer_id,
            t.amount,
            t.payment_method,
            t.failure_reason,
            round(diag.confidence, 2) if diag else "",
            act.action if act else "",
            dec.guardrail_status if dec else "",
            act.status if act else ""
        ])
    
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=recovery_report_{batch_id}.csv"}
    )

@app.post("/reset-db")
async def reset_database():
    """Drop and recreate all tables for a clean demo."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    SUPPORT_QUEUE.clear()
    return {"status": "ok", "message": "Database reset complete"}

@app.get("/transaction/{id}/audit-trail")
async def get_audit_trail(id: str, db: Session = Depends(get_db)):
    txn = db.query(Transaction).filter_by(transaction_id=id).first()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
        
    diag = db.query(Diagnosis).filter_by(transaction_id=id).all()
    decisions = db.query(Decision).filter_by(transaction_id=id).all()
    actions = db.query(Action).filter_by(transaction_id=id).all()
    
    # Generate LLM Narrative
    llm_narrative = "Insufficient data to generate reasoning."
    if diag and decisions:
        d = diag[0]
        dec = decisions[0]
        
        if groq_client:
            prompt = f"Transaction amount: {txn.amount}. Predicted reason: {d.predicted_reason} with confidence {d.confidence}. Proposed action: {dec.action}. Guardrail status: {dec.guardrail_status}. Guardrail reason: {dec.reason_string}. Summarize this into a single, punchy, plain-English sentence starting with the action taken. Do not include quotes or intro text. Make it read like an expert AI agent's internal log."
            try:
                chat_completion = await groq_client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt}],
                    model="llama-3.1-8b-instant",
                    temperature=0.3,
                    max_tokens=60
                )
                llm_narrative = chat_completion.choices[0].message.content.strip()
            except Exception as e:
                print(f"Groq API Error: {e}")
                llm_narrative = _get_fallback_narrative(d, dec)
        else:
            llm_narrative = _get_fallback_narrative(d, dec)
            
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

def _get_fallback_narrative(d, dec) -> str:
    action_map = {
        "smart_retry": "Retried via smart routing",
        "payment_link": "Dispatched a payment link",
        "reminder_nudge": "Sent a reminder nudge",
        "mandate_reauth": "Triggered mandate re-auth",
        "escalate_human": "Escalated to human review",
        "no_action": "Halted automated recovery"
    }
    action_str = action_map.get(dec.action, f"Executed {dec.action}")
    conf_str = f"high confidence ({int(d.confidence*100)}%)" if d.confidence >= 0.8 else f"moderate confidence ({int(d.confidence*100)}%)"
    reasoning_map = {
        "insufficient_balance": "because the account had insufficient funds.",
        "card_expired": "due to an expired card requiring customer to update payment details.",
        "card_blocked": "because the card has been blocked by the issuing bank.",
        "mandate_expired": "due to an expired UPI autopay mandate requiring re-authorization.",
        "bank_technical_decline": "because the upstream bank returned a technical decline.",
        "network_timeout": "because the payment gateway timed out during processing.",
        "customer_cancelled": "since the customer explicitly cancelled the mandate."
    }
    reason_str = reasoning_map.get(d.predicted_reason, f"due to {d.predicted_reason}.")
    
    if dec.guardrail_status == "blocked":
        guardrail_detail = dec.reason_string.split(':')[1].strip() if ':' in dec.reason_string else dec.reason_string
        return f"{action_str} {reason_str} However, this was blocked by guardrails: {guardrail_detail}"
    else:
        return f"{action_str} with {conf_str} {reason_str}"
