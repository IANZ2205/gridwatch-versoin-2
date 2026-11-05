"""Background replication loop for GridWatch.

Every N seconds, pull events from each peer and insert any we are missing.
SQLite's PRIMARY KEY on event_id makes this naturally idempotent.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
import urllib.error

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
        # 1. Fetch events from the peer
        url = f"{base_url}/api/replication/events"
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            # Peer unreachable; try again next cycle
            return

        remote_events = data.get("events", [])
        if not remote_events:
            return

        # 2. Find events we don't have yet
        local_ids = self.db.all_event_ids()
        missing = [ev for ev in remote_events if ev["event_id"] not in local_ids]
        
        if not missing:
            return

        # 3. Push them into our own DB (dedupe is automatic via PRIMARY KEY)
        inserted = 0
        for ev in missing:
            if self.db.insert_event(ev):
                inserted += 1
                self.hlc.receive(int(ev["hlc_time"]), int(ev["hlc_counter"]))
                
        if inserted > 0:
            print(f"[REPL] Pulled {inserted} event(s) from Node {peer_id}")