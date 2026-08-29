# 2 AM Failure Report: Connection Refusal & Event Loop Starvation

## The Incident
During extreme load testing using Locust (200 concurrent users with 0 wait time), the FastAPI backend completely buckled. Rather than returning HTTP 500s or database locking errors, the system crashed at the TCP layer, actively refusing connections.

## The Error Output (Locust Stack Trace)
```text
Error report
# occurrences      Error                                                                                               
------------------|---------------------------------------------------------------------------------------------------------------------------------------------
1557               GET /batches: ConnectionRefusedError(10061, '[WinError 10061] No connection could be made because the target machine actively refused it.')
540                POST /batch/run?count=2000: Failed to start batch:                                                  
------------------|---------------------------------------------------------------------------------------------------------------------------------------------
```

## Root-Cause Diagnosis
1. **Thread Pool Exhaustion**: FastAPI executes `BackgroundTasks` via `anyio.to_thread`, which utilizes a default thread pool limit of 40 worker threads.
2. **Synchronous DB Bottleneck**: When Locust pushed hundreds of `POST /batch/run` requests, it immediately spawned background tasks that attempted heavy, synchronous writes to the SQLite database (`audit_trail.db`). 
3. **Event Loop Starvation**: SQLite's write-lock serialized all 40 threads. With the thread pool fully saturated and hanging on DB commits, the main ASGI event loop (Uvicorn) was starved. 
4. **TCP Backlog Overflow**: Because Uvicorn's event loop was stalled, it could no longer `accept()` incoming TCP connections. The OS listen backlog queue rapidly filled up, causing Windows to throw `WinError 10061` and actively refuse all subsequent requests.

The current architecture—combining heavy synchronous SQLite writes and in-process BackgroundTasks—is inherently incapable of handling high concurrency.
