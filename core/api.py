"""HTTP API for GridWatch nodes."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.db import Database
from core.hlc import HybridLogicalClock
from core.config import NodeConfig


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class APIHandler(BaseHTTPRequestHandler):
    # Access the database and clock via self.server.app_state
    @property
    def db(self) -> Database:
        return self.server.app_state["db"]

    @property
    def hlc(self) -> HybridLogicalClock:
        return self.server.app_state["hlc"]

    @property
    def config(self) -> NodeConfig:
        return self.server.app_state["config"]

    def log_message(self, format, *args):
        # Suppress default logging to keep console clean during demos
        pass

    def _send_json(self, status_code: int, data: dict):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/health":
            self._send_json(200, {
                "status": "ok",
                "node_id": self.config.node_id,
                "port": self.config.port,
                "event_count": self.db.event_count()
            })
        elif self.path == "/api/events":
            events = self.db.list_events(limit=100)
            self._send_json(200, {"events": events})
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path == "/api/reports":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                self._send_json(400, {"error": "Empty body"})
                return

            try:
                body = json.loads(self.rfile.read(content_length))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON"})
                return

            # Check for idempotency (client-supplied UUID)
            idem_key = self.headers.get("X-Idempotency-Key") or body.get("idempotency_key")
            if idem_key:
                existing_eid = self.db.get_idempotency(idem_key)
                if existing_eid:
                    # Return the already-created event without making a duplicate
                    existing_event = self.db.get_event(existing_eid)
                    self._send_json(200, {"status": "duplicate", "event": existing_event})
                    return

            # Create the event
            event_id = str(uuid.uuid4())
            hlc_time, hlc_counter = self.hlc.now()
            
            event = {
                "event_id": event_id,
                "origin_node": self.config.node_id,
                "hlc_time": hlc_time,
                "hlc_counter": hlc_counter,
                "event_type": body.get("event_type", "POWER_LOST"),
                "area_id": body.get("area_id", "Unknown"),
                "source_type": body.get("source_type", "MANUAL"),
                "payload": body.get("payload", {}),
                "recorded_at": body.get("recorded_at", _now_iso()),
                "received_at": _now_iso()
            }

            self.db.insert_event(event)
            
            if idem_key:
                self.db.record_idempotency(idem_key, "API", event_id)

            self._send_json(201, {"status": "created", "event": event})
        else:
            self._send_json(404, {"error": "Not found"})


def create_server(config: NodeConfig, db: Database, hlc: HybridLogicalClock) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((config.host, config.port), APIHandler)
    server.app_state = {
        "config": config,
        "db": db,
        "hlc": hlc
    }
    return server