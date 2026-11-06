"""HTTP API for GridWatch nodes."""

from __future__ import annotations

import json
import uuid
import os
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from core.db import Database
from core.hlc import HybridLogicalClock
from core.config import NodeConfig


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class APIHandler(BaseHTTPRequestHandler):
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
        pass # Keep console clean

    def _log(self, msg: str):
        if "logs" in self.server.app_state:
            ts = datetime.now().strftime("%H:%M:%S")
            self.server.app_state["logs"].insert(0, f"[{ts}] {msg}")
            self.server.app_state["logs"] = self.server.app_state["logs"][:50]

    def _send_json(self, status_code: int, data: dict):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Idempotency-Key")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, filepath: str, content_type: str):
        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self._send_json(404, {"error": "File not found"})

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Idempotency-Key")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(200, {
                "status": "ok",
                "node_id": self.config.node_id,
                "port": self.config.port,
                "event_count": self.db.event_count()
            })
        elif path == "/api/events":
            events = self.db.list_events(limit=100)
            self._send_json(200, {"events": events})
        elif path == "/api/status":
            self._send_json(200, {"areas": self.db.get_derived_status()})
        elif path == "/api/logs":
            self._send_json(200, {"logs": self.server.app_state.get("logs", [])})
        elif path == "/api/replication/events":
            events = self.db.list_events(limit=10000)
            self._send_json(200, {"events": events})
        elif path == "/" or path == "/index.html":
            self._serve_file("static/index.html", "text/html")
        elif path == "/style.css":
            self._serve_file("static/style.css", "text/css")
        elif path == "/app.js":
            self._serve_file("static/app.js", "application/javascript")
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/reports":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                self._send_json(400, {"error": "Empty body"})
                return

            try:
                body = json.loads(self.rfile.read(content_length))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON"})
                return

            idem_key = self.headers.get("X-Idempotency-Key") or body.get("idempotency_key")
            if idem_key:
                existing_eid = self.db.get_idempotency(idem_key)
                if existing_eid:
                    existing_event = self.db.get_event(existing_eid)
                    self._send_json(200, {"status": "duplicate", "event": existing_event})
                    return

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
                "payload": json.dumps(body.get("payload", {})),
                "recorded_at": body.get("recorded_at", _now_iso()),
                "received_at": _now_iso()
            }

            self.db.insert_event(event)
            
            if idem_key:
                self.db.record_idempotency(idem_key, "API", event_id)

            self._log(f"Accepted report from {event['area_id']} ({event['event_type']})")
            self._send_json(201, {"status": "created", "event": event})
            
        elif path == "/api/replication/events":
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length == 0:
                self._send_json(400, {"error": "Empty body"})
                return
            
            try:
                body = json.loads(self.rfile.read(content_length))
                incoming_events = body.get("events", [])
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON"})
                return
            
            inserted = 0
            for ev in incoming_events:
                if self.db.insert_event(ev):
                    inserted += 1
                    self.hlc.receive(int(ev["hlc_time"]), int(ev["hlc_counter"]))
            
            if inserted > 0:
                self._log(f"Synced {inserted} events from a peer")
            self._send_json(200, {"status": "ok", "inserted": inserted})
            
        elif path == "/api/admin/kill":
            self._log("ADMIN: Received kill command! Shutting down...")
            self._send_json(200, {"status": "dying"})
            
            def crash():
                time.sleep(0.5) # Give the HTTP response time to send
                os._exit(1)     # Forcefully kill the Python process
                
            threading.Thread(target=crash).start()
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