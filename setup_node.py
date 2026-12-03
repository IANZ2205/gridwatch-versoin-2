"""GridWatch Setup Wizard.
Configures a laptop to act as a node in the distributed system (LAN mode).
Generates both the backend config (node_X.json) and the frontend map (cluster.json).
"""

import json
import os

def get_input(prompt, default=""):
    result = input(prompt).strip()
    return result if result else default

def main():
    print("=======================================================")
    print("           GRIDWATCH LAN SETUP WIZARD")
    print("=======================================================")
    print("This wizard will configure this laptop to join the cluster.\n")

    node_id = get_input("Enter this node's ID (A, B, or C): ").upper()
    while node_id not in ['A', 'B', 'C']:
        print("Invalid ID. Please enter A, B, or C.")
        node_id = get_input("Enter this node's ID (A, B, or C): ").upper()

    print(f"\nConfiguring Node {node_id}...")
    print("Enter the IP addresses for the cluster (e.g., 192.168.1.10).")
    print("If you are running everything on ONE laptop, press Enter for all to use 127.0.0.1.\n")

    ip_a = get_input("IP address for Node A [127.0.0.1]: ", "127.0.0.1")
    ip_b = get_input("IP address for Node B [127.0.0.1]: ", "127.0.0.1")
    ip_c = get_input("IP address for Node C [127.0.0.1]: ", "127.0.0.1")

    # Map ports
    ports = {'A': 8101, 'B': 8102, 'C': 8103}
    ips = {'A': ip_a, 'B': ip_b, 'C': ip_c}

    # 1. Generate the Frontend cluster.json map
    os.makedirs("static", exist_ok=True)
    cluster_map = {
        "A": f"http://{ip_a}:8101",
        "B": f"http://{ip_b}:8102",
        "C": f"http://{ip_c}:8103"
    }
    with open("static/cluster.json", "w") as f:
        json.dump(cluster_map, f, indent=4)
    print("\n✅ Created static/cluster.json (Frontend routing map)")

    # 2. Generate this node's backend config
    os.makedirs("configs", exist_ok=True)
    
    peers = []
    for peer_id in ['A', 'B', 'C']:
        if peer_id != node_id:
            peers.append({
                "node_id": peer_id,
                "base_url": f"http://{ips[peer_id]}:{ports[peer_id]}"
            })

    config = {
        "node_id": node_id,
        "host": "0.0.0.0", # Binds to all interfaces so LAN can connect
        "port": ports[node_id],
        "db_path": f"data/node_{node_id.lower()}.db",
        "peer_secret": "gridwatch-dev-secret",
        "replication_interval_sec": 3.0,
        "peers": peers
    }

    config_path = f"configs/node_{node_id.lower()}.json"
    with open(config_path, "w") as f:
        json.dump(config, f, indent=4)
    print(f"✅ Created {config_path} (Backend networking config)")

    print("\n=======================================================")
    print("SETUP COMPLETE!")
    print(f"To start this node, run: python run_node.py {node_id}")
    print("=======================================================")

if __name__ == "__main__":
    main()