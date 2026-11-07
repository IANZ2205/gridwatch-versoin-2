"""Background replication loop for GridWatch."""

from __future__ import annotations

import json
import threading
import urllib.request
import hmac
import hashlib

from core.config import NodeConfig
from core.db import Database
from core.hlc import HybridLogicalClock


class Replicator(threading.Thread):
    def __init__(self, config: NodeConfig, db: Database, hlc: HybridLogicalClock) -> None:
        super().__init__(daemon=True)
        self.config = config
        self.db = db
        self.hlc = hlc
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            for peer in self.config.peers:
                if self._stop_event.is_set():
                    break
                self._sync_with_peer(peer.base_url, peer.node_id)
            self._stop_event.wait(self.config.replication_interval_sec)

    def _sync_with_peer(self, base_url: str, peer_id: str) -> None:
        url = f"{base_url}/api/replication/events"
        
        # 1. Fetch events from the peer (Pull)
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            return # Peer unreachable

        remote_events = data.get("events", [])
        
        # 2. Insert missing events locally
        local_ids = self.db.all_event_ids()
        remote_ids = {ev["event_id"] for ev in remote_events}
        
        inserted = 0
        for ev in remote_events:
            if ev["event_id"] not in local_ids:
                if self.db.insert_event(ev):
                    inserted += 1
                    self.hlc.receive(int(ev["hlc_time"]), int(ev["hlc_counter"]))
                    
        if inserted > 0:
            print(f"[REPL] Pulled {inserted} event(s) from Node {peer_id}")

        # 3. Push events the peer is missing (with HMAC signature)
        missing_for_peer = [self.db.get_event(eid) for eid in local_ids if eid not in remote_ids]
        
        if not missing_for_peer:
            return

        push_payload = json.dumps({"events": missing_for_peer}).encode('utf-8')
        secret = self.config.peer_secret.encode('utf-8')
        signature = hmac.new(secret, push_payload, hashlib.sha256).hexdigest()
        
        try:
            req = urllib.request.Request(
                url,
                data=push_payload,
                headers={
                    "Content-Type": "application/json",
                    "X-Peer-Signature": signature
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                pass
            print(f"[REPL] Pushed {len(missing_for_peer)} event(s) to Node {peer_id}")
        except Exception as e:
            pass