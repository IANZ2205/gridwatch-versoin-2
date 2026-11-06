"""Simulated IoT Smart Meters for GridWatch.

Continuously generates realistic power grid telemetry (heartbeats, power loss, 
and restoration events) and sends them to the cluster to demonstrate live system activity.
"""

import json
import random
import time
import urllib.request
import uuid

NODES = ["http://127.0.0.1:8101", "http://127.0.0.1:8102", "http://127.0.0.1:8103"]
REGIONS = ["Kampala", "Wandegeya", "Kikoni", "Nakawa", "Kawempe"]
DEVICES = [f"meter-{i:03d}" for i in range(1, 11)] # 10 simulated devices

def send_event(node_url, area_id, event_type, device_id):
    url = f"{node_url}/api/reports"
    idem_key = str(uuid.uuid4())
    
    payload = {
        "area_id": area_id,
        "event_type": event_type,
        "source_type": "DEVICE",
        "payload": {"device_id": device_id, "voltage": round(random.uniform(210, 240), 1)}
    }
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Idempotency-Key": idem_key},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=2) as resp:
            pass
    except Exception:
        pass # Ignore if node is down, another will catch it next time

def main():
    print("⚡ IoT Device Simulator Started. Press Ctrl+C to stop.")
    print(f"Simulating {len(DEVICES)} smart meters across {len(REGIONS)} regions...")
    
    while True:
        # Pick a random device, region, and node (to distribute load)
        device = random.choice(DEVICES)
        region = random.choice(REGIONS)
        node = random.choice(NODES)
        
        # 80% chance of heartbeat, 15% power lost, 5% power restored
        roll = random.random()
        if roll < 0.80:
            event_type = "HEARTBEAT"
        elif roll < 0.95:
            event_type = "POWER_LOST"
        else:
            event_type = "POWER_RESTORED"
            
        send_event(node, region, event_type, device)
        print(f"[{event_type}] Sent from {device} in {region} -> Node {node[-1]}")
        
        # Wait between 1 to 3 seconds before the next reading
        time.sleep(random.uniform(1.0, 3.0))

if __name__ == "__main__":
    main()