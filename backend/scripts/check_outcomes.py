import redis
import sys

def check():
    try:
        r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        r.ping()
    except redis.exceptions.ConnectionError:
        print("Error: Could not connect to Redis at localhost:6379. Is it running?")
        sys.exit(1)

    print("Executing: XRANGE recovery.outcomes - +")
    outcomes = r.xrange("recovery.outcomes", "-", "+")
    
    print(f"\nTotal outcomes found: {len(outcomes)}\n")
    for _id, data in outcomes:
        txn_id = data.get('transaction_id')
        action = data.get('action')
        status = data.get('status')
        reason = data.get('diagnosed_reason')
        print(f"[{_id}] Txn: {txn_id} | Diagnosed: {reason} -> Action Taken: {action} ({status})")

if __name__ == "__main__":
    check()
