"""Automatically configures the system for Single-Laptop Simulation Mode."""
import json
import os

def main():
    print("Configuring system for SINGLE-LAPTOP SIMULATION...")
    
    os.makedirs("static", exist_ok=True)
    os.makedirs("configs", exist_ok=True)
    os.makedirs("data", exist_ok=True)

    # 1. Frontend Map (all localhost)
    cluster_map = {
        "A": "http://127.0.0.1:8101",
        "B": "http://127.0.0.1:8102",
        "C": "http://127.0.0.1:8103"
    }
    with open("static/cluster.json", "w") as f:
        json.dump(cluster_map, f, indent=4)

    # 2. Backend Configs
    ports = {'A': 8101, 'B': 8102, 'C': 8103}
    for node_id in ['A', 'B', 'C']:
        peers = []
        for peer_id in ['A', 'B', 'C']:
            if peer_id != node_id:
                peers.append({
                    "node_id": peer_id,
                    "base_url": f"http://127.0.0.1:{ports[peer_id]}"
                })
                
        config = {
            "node_id": node_id,
            "host": "0.0.0.0",
            "port": ports[node_id],
            "db_path": f"data/node_{node_id.lower()}.db",
            "peer_secret": "gridwatch-dev-secret",
            "replication_interval_sec": 3.0,
            "peers": peers
        }
        
        with open(f"configs/node_{node_id.lower()}.json", "w") as f:
            json.dump(config, f, indent=4)

    print("✅ Simulation Configuration Complete.")

if __name__ == "__main__":
    main()