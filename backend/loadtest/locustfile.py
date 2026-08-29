from locust import HttpUser, task, constant
import json

class RecoveryAgentLoadTest(HttpUser):
    wait_time = constant(0)  # NO WAITING!

    @task(1)
    def trigger_massive_batch(self):
        # Fire off an oversized batch to tie up background threads and DB connections
        with self.client.post("/batch/run?count=2000", catch_response=True) as response:
            if response.status_code == 200:
                batch_id = response.json().get("batch_id")
                # Immediately start hammering the status and metrics endpoints
                for _ in range(10):
                    self.client.get(f"/batch/{batch_id}/status")
                    self.client.get(f"/batch/{batch_id}/metrics")
            else:
                response.failure(f"Failed to start batch: {response.text}")

    @task(3)
    def hammer_dashboard(self):
        # Simulate active dashboard users constantly pulling the list of batches
        self.client.get("/batches")
