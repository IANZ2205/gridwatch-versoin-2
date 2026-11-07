# GridWatch: Fault-Tolerant Distributed Power Monitor

GridWatch is an active-active distributed system designed to monitor power outages. It consists of three independent nodes (A, B, and C) that communicate over HTTP to ensure high availability and eventual consistency.

## Architecture & Features
- **Active-Active**: Any node can accept a write at any time.
- **Eventual Consistency**: Nodes share missing events via a background anti-entropy replication loop (runs every 3 seconds).
- **Idempotency**: Client-generated UUIDs prevent duplicate reports if a request is retried.
- **Hybrid Logical Clocks (HLC)**: Ensures deterministic ordering of events across nodes, even with clock drift.
- **Client Failover**: The browser UI automatically detects if a node dies and seamlessly switches to a healthy node without page refreshes.
- **SQLite WAL Mode**: Handles concurrent reads and writes safely.

## Setup & Run Instructions

### Prerequisites
- Python 3.10+ (No external dependencies required, standard library only).

### 1. Start the Cluster
You need three separate terminal windows to run the three nodes.
Open Terminal 1: `python run_node.py A`
Open Terminal 2: `python run_node.py B`
Open Terminal 3: `python run_node.py C`

### 2. Open the Dashboard
Open a browser and navigate to:
- Node A: `http://127.0.0.1:8101`
- Node B: `http://127.0.0.1:8102`
- Node C: `http://127.0.0.1:8103`

### 3. Run the Automated Load Test
To verify concurrency and eventual consistency, open a 4th terminal and run:
`python scripts/smoke_test.py`
## Failure Lab & Admin Panel
The system includes a built-in Administration panel accessible via the UI. 
- You can force-kill any node process.
- You can spawn a new node process directly from the browser (uses `subprocess.Popen`).
- HMAC-SHA256 signatures protect the replication endpoint from unauthorized access.