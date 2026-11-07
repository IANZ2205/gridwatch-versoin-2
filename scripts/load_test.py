"""Performance and Scalability Evaluation for GridWatch.
Measures throughput and response time under different concurrent loads.
"""
import time
import urllib.request
import json
import uuid
import threading

NODE = "http://127.0.0.1:8101/api/reports"

def send_request(latencies):
    start = time.time()
    idem_key = str(uuid.uuid4())
    body = json.dumps({"area_id": "LoadTest", "event_type": "HEARTBEAT"}).encode()
    req = urllib.request.Request(
        NODE, data=body, 
        headers={"Content-Type": "application/json", "X-Idempotency-Key": idem_key},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            pass
        end = time.time()
        latencies.append((end - start) * 1000) # Convert to milliseconds
    except Exception as e:
        pass

def run_test(num_clients, requests_per_client=10):
    print(f"\\n--- Running Test: {num_clients} Concurrent Clients ---")
    total_requests = num_clients * requests_per_client
    latencies = []
    
    start_time = time.time()
    threads = []
    for _ in range(num_clients):
        def worker():
            for _ in range(requests_per_client):
                send_request(latencies)
        t = threading.Thread(target=worker)
        threads.append(t)
        t.start()

    for t in threads:
        t.join()
    end_time = time.time()
    
    duration = end_time - start_time
    throughput = total_requests / duration
    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    
    print(f"Total Requests: {total_requests}")
    print(f"Time Taken: {duration:.2f} seconds")
    print(f"Throughput: {throughput:.2f} req/sec")
    print(f"Average Response Time: {avg_latency:.2f} ms")

if __name__ == "__main__":
    print("Starting GridWatch Performance Evaluation...")
    run_test(10, 10)   # 10 clients, 10 requests each (100 total)
    run_test(50, 10)   # 50 clients, 10 requests each (500 total)
    run_test(100, 10)  # 100 clients, 10 requests each (1000 total)