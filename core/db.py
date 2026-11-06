"""SQLite persistence layer for GridWatch."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id        TEXT PRIMARY KEY,
    origin_node     TEXT NOT NULL,
    hlc_time        INTEGER NOT NULL,
    hlc_counter     INTEGER NOT NULL,
    event_type      TEXT NOT NULL,
    area_id         TEXT NOT NULL,
    source_type     TEXT NOT NULL,
    payload         TEXT NOT NULL,
    recorded_at     TEXT NOT NULL,
    received_at     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_origin_hlc
    ON events (origin_node, hlc_time, hlc_counter);

CREATE INDEX IF NOT EXISTS idx_events_received
    ON events (received_at DESC);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    key         TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    event_id    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class Database:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            isolation_level=None,
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute("PRAGMA foreign_keys=ON")
        with self._lock:
            self._conn.executescript(_SCHEMA)

    def close(self):
        with self._lock:
            self._conn.close()

    def insert_event(self, event):
        required = (
            "event_id", "origin_node", "hlc_time", "hlc_counter",
            "event_type", "area_id", "source_type", "payload",
            "recorded_at", "received_at",
        )
        missing = [k for k in required if k not in event]
        if missing:
            raise ValueError("insert_event missing fields: " + repr(missing))

        payload = event["payload"]
        if not isinstance(payload, str):
            payload = json.dumps(payload, separators=(",", ":"), sort_keys=True)

        with self._lock:
            try:
                self._conn.execute("BEGIN IMMEDIATE")
                self._conn.execute(
                    "INSERT INTO events (event_id, origin_node, hlc_time, "
                    "hlc_counter, event_type, area_id, source_type, payload, "
                    "recorded_at, received_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        event["event_id"],
                        event["origin_node"],
                        int(event["hlc_time"]),
                        int(event["hlc_counter"]),
                        event["event_type"],
                        event["area_id"],
                        event["source_type"],
                        payload,
                        event["recorded_at"],
                        event["received_at"],
                    ),
                )
                self._conn.execute("COMMIT")
                return True
            except sqlite3.IntegrityError:
                self._conn.execute("ROLLBACK")
                return False
            except Exception:
                try:
                    self._conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise

    def record_idempotency(self, key, source, event_id):
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO idempotency_keys "
                "(key, source, event_id, created_at) VALUES (?,?,?,?)",
                (key, source, event_id, _now_iso()),
            )

    def get_idempotency(self, key):
        with self._lock:
            row = self._conn.execute(
                "SELECT event_id FROM idempotency_keys WHERE key = ?", (key,)
            ).fetchone()
        return row["event_id"] if row else None

    def get_event(self, event_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
        return dict(row) if row else None

    def list_events(self, limit=100):
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM events ORDER BY hlc_time DESC, "
                "hlc_counter DESC LIMIT ?", (int(limit),)
            ).fetchall()
        return [dict(r) for r in rows]

    def all_event_ids(self):
        with self._lock:
            rows = self._conn.execute("SELECT event_id FROM events").fetchall()
        return {r["event_id"] for r in rows}

    def event_count(self):
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM events").fetchone()
        return int(row["n"])
    def get_derived_status(self) -> dict:
        """Derive the current power state for each area based on event history."""
        with self._lock:
            # Get all events ordered by time
            rows = self._conn.execute(
                "SELECT area_id, event_type FROM events ORDER BY hlc_time ASC, hlc_counter ASC"
            ).fetchall()
            
        areas = {}
        # We'll use a simple rule: 
        # - Start with UNKNOWN.
        # - 3+ consecutive POWER_LOST = CONFIRMED OUT
        # - 1-2 POWER_LOST = SUSPECTED
        # - POWER_RESTORED = OPERATIONAL
        
        # First, group events by area
        area_events = {}
        for r in rows:
            area = r["area_id"]
            if area not in area_events:
                area_events[area] = []
            area_events[area].append(r["event_type"])
            
        for area, events in area_events.items():
            lost_count = 0
            status = "UNKNOWN"
            
            # Look at the most recent events to determine state
            for ev_type in reversed(events):
                if ev_type == "POWER_RESTORED":
                    status = "OPERATIONAL"
                    break
                elif ev_type == "POWER_LOST":
                    lost_count += 1
                    if lost_count >= 3:
                        status = "CONFIRMED OUT"
                        break
                    else:
                        status = "SUSPECTED"
            
            areas[area] = {
                "status": status,
                "event_count": len(events)
            }
            
        return areas