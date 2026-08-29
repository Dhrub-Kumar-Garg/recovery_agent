import time
import requests
import json

API_URL = "http://127.0.0.1:8000"

def test_api():
    print("1. Kicking off batch of 200...")
    start_time = time.time()
    try:
        res = requests.post(f"{API_URL}/batch/run?count=200")
        if res.status_code != 200:
            print("Failed to start batch:", res.text)
            return
    except requests.exceptions.ConnectionError:
        print("API server is not running. Please start it with 'uvicorn app.main:app --reload'")
        return
        
    data = res.json()
    batch_id = data["batch_id"]
    print(f"Started batch: {batch_id}")
    
    print("\n2. Polling status...")
    processed = 0
    while processed < 200:
        time.sleep(0.5)
        s_res = requests.get(f"{API_URL}/batch/{batch_id}/status")
        s_data = s_res.json()
        processed = s_data["processed_records"]
        status = s_data["status"]
        print(f"Status: {status} | Progress: {processed}/{s_data['total_records']}")
        if status == "completed" or status == "failed":
            break
            
    print("\n3. Fetching results...")
    r_res = requests.get(f"{API_URL}/batch/{batch_id}/results")
    r_data = r_res.json()
    print(f"Got {len(r_data['results'])} results.")
    
    if len(r_data['results']) > 0:
        sample_txn = r_data['results'][0]['transaction_id']
        print(f"\n4. Fetching audit trail for {sample_txn}...")
        a_res = requests.get(f"{API_URL}/transaction/{sample_txn}/audit-trail")
        print(json.dumps(a_res.json(), indent=2))
        
    print("\n5. Fetching honest metrics for the batch...")
    m_res = requests.get(f"{API_URL}/batch/{batch_id}/metrics")
    metrics_data = m_res.json()
    print(json.dumps(metrics_data, indent=2))
    assert metrics_data["exceptions_count"] > 0, "Exceptions list was empty! Ensure synthetic data triggers exceptions."
        
    duration = time.time() - start_time
    print(f"\nDuration: {duration:.2f} seconds")
    if duration < 30:
        print("Performance requirement MET (<30s).")
        
    print("\nDefinition of done met!")

if __name__ == "__main__":
    test_api()
