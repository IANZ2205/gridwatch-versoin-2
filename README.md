# GridWatch

GridWatch is a small, active-active distributed power outage monitor. Three independent Python nodes accept reports and synchronize events over HTTP, while a browser dashboard monitors cluster health and demonstrates node failure and recovery.

## Features

- **Active-active nodes:** Any node can accept reports.
- **Eventual consistency:** Nodes exchange missing events in a background anti-entropy loop (3-second interval by default).
- **Deterministic event ordering:** Hybrid Logical Clocks (HLC) order events across nodes.
- **Idempotent report submission:** Optional idempotency keys prevent duplicate reports after retries.
- **Dashboard failover:** The browser switches to an available node when its current node stops responding.
- **Failure lab:** Inspect node health and replication, simulate a network partition, and stop or restart a node.
- **Signed peer replication:** Replication writes require an HMAC-SHA256 signature.
- **SQLite storage:** Each node stores its own event log in SQLite.

## Requirements

- Python 3.10 or later
- No third-party Python packages; the application uses the Python standard library.
- Windows batch files are provided for the quick-start workflows. The Python commands also work from a terminal on other platforms.

## Run a three-node demo on one computer

1. Open a terminal in the project directory.
2. Run:

   ```bat
   Run_Mode_1_Simulation.bat
   ```

   This prepares local node configuration, starts nodes A, B, and C in separate terminal windows, and opens the dashboard.
3. If the browser does not open automatically, visit <http://127.0.0.1:8101>.
4. Optionally start simulated smart-meter reports in another terminal:

   ```bat
   2_Start_IoT_Simulator.bat
   ```

   Stop the simulator with Ctrl+C.

Alternatively, start each node manually in separate terminals:

```text
python scripts/setup_simulation.py
python run_node.py A
python run_node.py B
python run_node.py C
```

The dashboard is available on ports 8101, 8102, and 8103. The included smoke and load tests use the local cluster addresses.

## Run across computers on a LAN

Use three computers on a trusted local network. Ensure the firewall permits inbound TCP traffic on ports 8101–8103.

1. On each computer, run `0_Setup_Wizard.bat` (or `Run_Mode_2_LAN_Node.bat`).
2. Enter that computer's node ID (`A`, `B`, or `C`) and the LAN IPv4 addresses for all three nodes. Find an address with `ipconfig` on Windows.
3. Use the same three addresses and the same peer secret on every node. The setup wizard writes the node's backend config and the dashboard's `static/cluster.json` map.
4. Start the configured node with `python run_node.py A` (replace `A` with the node ID configured on that computer). If using `Run_Mode_2_LAN_Node.bat`, it prompts for the node ID and starts it after setup.
5. Open `http://<node-A-ip>:8101` from a browser on the LAN.

The setup wizard defaults peer authentication to `gridwatch-dev-secret`. For a LAN deployment, change `peer_secret` in each `configs/node_*.json` file to the same non-default value.

## Dashboard and API

The dashboard includes cluster health, outage/event reporting, replication status, logs, and failure-lab controls. Each node serves the dashboard and these main API routes:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Node status and event count |
| `GET` | `/api/events` | Recent events |
| `GET` | `/api/status` | Derived area status |
| `POST` | `/api/reports` | Submit a report; accepts an optional `X-Idempotency-Key` header |
| `POST` | `/api/incidents/acknowledge` | Acknowledge an incident |

Peer replication uses `/api/replication/events`. The dashboard's failure-lab controls use `/api/admin/*`.

## Tests and evaluation

Start the three-node local cluster first, then run:

```text
python scripts/smoke_test.py
python scripts/load_test.py
```

The smoke test submits concurrent reports and checks that all nodes converge. The load test measures response latency and throughput at several concurrency levels.

## Security and scope

GridWatch is an educational/demo project, not a production-ready monitoring service. The HTTP API, dashboard, and admin/failure-lab endpoints do not implement user authentication or authorization; the HMAC signature protects peer replication only. Nodes bind to all network interfaces by default. Run it only on a trusted network, do not expose it directly to the internet, and replace the example peer secret before LAN testing. HTTP traffic is not encrypted.
