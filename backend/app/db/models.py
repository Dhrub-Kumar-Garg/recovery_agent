from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text
from datetime import datetime, timezone
from .database import Base

class Transaction(Base):
    __tablename__ = "transactions"
    
    transaction_id = Column(String, primary_key=True, index=True)
    batch_id = Column(String, index=True, nullable=True)
    customer_id = Column(String, index=True)
    amount = Column(Float)
    scheduled_date = Column(String)
    attempt_number = Column(Integer)
    status = Column(String)
    failure_reason = Column(String, nullable=True)
    payment_method = Column(String, nullable=True, default="unknown")
    
class Diagnosis(Base):
    __tablename__ = "diagnoses"
    
    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String, index=True)
    predicted_reason = Column(String)
    confidence = Column(Float)
    evidence = Column(Text)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
class Decision(Base):
    __tablename__ = "decisions"
    
    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String, index=True)
    action = Column(String)
    reason_string = Column(Text)
    guardrail_status = Column(String)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
class Action(Base):
    __tablename__ = "actions"
    
    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String, index=True)
    action = Column(String)
    status = Column(String)
    simulated = Column(Boolean)
    detail = Column(Text)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class BatchRun(Base):
    __tablename__ = "batch_runs"
    
    batch_id = Column(String, primary_key=True, index=True)
    status = Column(String, default="running")
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    finished_at = Column(DateTime, nullable=True)
    total_records = Column(Integer, default=0)
    recovered_count = Column(Integer, default=0)
    recovered_amount = Column(Float, default=0.0)
    exceptions_count = Column(Integer, default=0)
    naive_recovered_count = Column(Integer, default=0)
    naive_recovered_amount = Column(Float, default=0.0)
    customer_friction_score = Column(Float, default=0.0)
