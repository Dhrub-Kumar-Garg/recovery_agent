import os
import sys
import csv
import json
import redis

def replay_events():
    # Connect to local Redis
    try:
        r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        r.ping() # test connection
    except redis.exceptions.ConnectionError:
        print("Error: Could not connect to Redis at localhost:6379. Is it running?")
        sys.exit(1)
        
    data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')
    stream_in = "payment.failures"
    
    if not os.path.exists(data_path):
        print(f"Error: {data_path} not found.")
        sys.exit(1)
        
    count = 0
    print(f"Reading events from {data_path}...")
    with open(data_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('status') == 'failed':
                # payload fields must be strings
                payload = {"record": json.dumps(row)}
                r.xadd(stream_in, payload)
                count += 1
                if count >= 20: # Only replay 20 events as per requirements
                    break
                    
    print(f"Success: Published {count} failed payment events to stream '{stream_in}'.")
    print("These should now be picked up by consumer.py if it is running.")

if __name__ == "__main__":
    replay_events()
