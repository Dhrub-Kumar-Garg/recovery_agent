import os
import sys
import redis
import time
import json
from datetime import datetime, timezone

# Ensure we can import app modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.batch_runner import process_batch_in_process

def run_worker():
    r = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
    
    stream_in = "batch.jobs"
    group_name = "batch_workers"
    consumer_name = "worker_1"
    
    try:
        r.xgroup_create(stream_in, group_name, id='0-0', mkstream=True)
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise
            
    print(f"[*] Started batch worker '{consumer_name}' for group '{group_name}' on stream '{stream_in}'")
    
    while True:
        try:
            messages = r.xreadgroup(group_name, consumer_name, {stream_in: '>'}, count=1, block=5000)
            if not messages:
                continue
                
            for stream, msg_list in messages:
                for msg_id, msg_data in msg_list:
                    batch_id = msg_data.get("batch_id")
                    count = int(msg_data.get("count", 50))
                    
                    print(f"\n[->] Processing batch job {batch_id} with count {count}")
                    
                    # Run the batch process (synchronously)
                    process_batch_in_process(batch_id, count, redis_client=r)
                    
                    # Ack message
                    r.xack(stream_in, group_name, msg_id)
                    print(f"[<-] Finished batch job {batch_id}")
                    
        except KeyboardInterrupt:
            print("Shutting down consumer...")
            break
        except redis.exceptions.ConnectionError:
            print("[!] Redis connection failed. Is Redis running?")
            time.sleep(2)
        except Exception as e:
            print(f"[!] Error processing batch job: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(1)

if __name__ == "__main__":
    run_worker()
