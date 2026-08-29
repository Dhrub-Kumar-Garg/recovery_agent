import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.database import SessionLocal
from app.db.models import Transaction, Diagnosis, Decision, Action

def verify():
    db = SessionLocal()
    
    txn_count = db.query(Transaction).count()
    diag_count = db.query(Diagnosis).count()
    dec_count = db.query(Decision).count()
    act_count = db.query(Action).count()
    
    print("--- Database Table Counts ---")
    print(f"Transactions: {txn_count}")
    print(f"Diagnoses:    {diag_count}")
    print(f"Decisions:    {dec_count}")
    print(f"Actions:      {act_count}")
    
    if txn_count > 0:
        assert txn_count == diag_count == dec_count == act_count, "Row counts do not match!"
        print("\nSUCCESS: All four tables have matching row counts.")
        
        # Join to show the full decision path
        sample_txn = db.query(Transaction).first()
        txn_id = sample_txn.transaction_id
        
        print(f"\n--- Audit Trail for Transaction {txn_id} ---")
        
        diag = db.query(Diagnosis).filter_by(transaction_id=txn_id).first()
        dec = db.query(Decision).filter_by(transaction_id=txn_id).first()
        act = db.query(Action).filter_by(transaction_id=txn_id).first()
        
        print(f"1. Input:      Attempt {sample_txn.attempt_number} for {sample_txn.amount} INR via {sample_txn.status}")
        print(f"2. Diagnosis:  {diag.predicted_reason} (Conf: {diag.confidence:.2f})")
        print(f"3. Policy/GR:  {dec.action} | GR Status: {dec.guardrail_status}")
        print(f"4. Executor:   {act.status} | Detail: {act.detail}")
    else:
        print("\nNo rows found in the database. Ensure the consumer processed events.")

    db.close()

if __name__ == "__main__":
    verify()
