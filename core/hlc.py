"""Hybrid Logical Clock (HLC) for GridWatch.

HLC combines physical wall-clock time (in ms) with a logical counter so
that distributed events can be totally ordered even if host clocks drift.

Rules:
  - now(): local tick. If wall clock > last physical, use wall clock,
    reset counter. Otherwise keep physical and increment counter.
  - receive(remote): merge with a peer's (physical, counter). New physical
    is max(local, remote, wall). Counter handles ties deterministically.
  - The tuple (physical, counter, origin_node) is the final tie-breaker
    for event ordering, so ordering is stable across nodes.
"""

from __future__ import annotations

import threading
import time


def _wall_ms() -> int:
    return int(time.time() * 1000)


class HybridLogicalClock:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._physical = 0
        self._counter = 0

    def now(self) -> tuple[int, int]:
        """Return (physical_ms, counter) for a locally generated event."""
        with self._lock:
            wall = _wall_ms()
            if wall > self._physical:
                self._physical = wall
                self._counter = 0
            else:
                self._counter += 1
            return self._physical, self._counter

    def receive(self, remote_physical: int, remote_counter: int) -> tuple[int, int]:
        """Merge a peer's HLC timestamp with ours; return our new timestamp."""
        with self._lock:
            wall = _wall_ms()
            max_p = max(self._physical, remote_physical, wall)

            if max_p == self._physical == remote_physical:
                self._counter = max(self._counter, remote_counter) + 1
            elif max_p == self._physical:
                self._counter += 1
            elif max_p == remote_physical:
                self._counter = remote_counter + 1
            else:
                self._counter = 0

            self._physical = max_p
            return self._physical, self._counter

    def snapshot(self) -> tuple[int, int]:
        """Read the current HLC without advancing it (for reporting)."""
        with self._lock:
            return self._physical, self._counter