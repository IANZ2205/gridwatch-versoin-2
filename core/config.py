"""Node configuration loader and validator for GridWatch.

Loads a JSON config file describing a single node (its identity, bind address,
local database path, and the peers it will replicate with). Validation is strict
so that a misconfigured node fails loudly at startup rather than silently
misbehaving later during replication.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Peer:
    node_id: str
    base_url: str


@dataclass(frozen=True)
class NodeConfig:
    node_id: str
    host: str
    port: int
    db_path: str
    peer_secret: str
    replication_interval_sec: float
    peers: tuple[Peer, ...]


_REQUIRED_KEYS = {
    "node_id",
    "host",
    "port",
    "db_path",
    "peer_secret",
    "replication_interval_sec",
    "peers",
}


class ConfigError(ValueError):
    """Raised when a node config file is missing or invalid."""


def load_config(path: str | Path) -> NodeConfig:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"Config file not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config {path} is not valid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError(f"Config {path} must be a JSON object")

    missing = _REQUIRED_KEYS - raw.keys()
    if missing:
        raise ConfigError(f"Config {path} missing required keys: {sorted(missing)}")

    node_id = str(raw["node_id"]).strip().upper()
    if not node_id:
        raise ConfigError("node_id must be a non-empty string")

    host = str(raw["host"]).strip()
    if not host:
        raise ConfigError("host must be a non-empty string")

    try:
        port = int(raw["port"])
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"port must be an integer, got {raw['port']!r}") from exc
    if not (1 <= port <= 65535):
        raise ConfigError(f"port must be in 1..65535, got {port}")

    db_path = str(raw["db_path"]).strip()
    if not db_path:
        raise ConfigError("db_path must be a non-empty string")

    peer_secret = str(raw["peer_secret"])
    if not peer_secret:
        raise ConfigError("peer_secret must be a non-empty string")

    try:
        repl_interval = float(raw["replication_interval_sec"])
    except (TypeError, ValueError) as exc:
        raise ConfigError(
            f"replication_interval_sec must be a number, got "
            f"{raw['replication_interval_sec']!r}"
        ) from exc
    if repl_interval <= 0:
        raise ConfigError(
            f"replication_interval_sec must be > 0, got {repl_interval}"
        )

    peers_raw = raw["peers"]
    if not isinstance(peers_raw, list) or not peers_raw:
        raise ConfigError("peers must be a non-empty list")

    peers: list[Peer] = []
    seen_ids: set[str] = set()
    for i, p in enumerate(peers_raw):
        if not isinstance(p, dict) or "node_id" not in p or "base_url" not in p:
            raise ConfigError(
                f"peers[{i}] must be an object with node_id and base_url"
            )
        pid = str(p["node_id"]).strip().upper()
        if not pid:
            raise ConfigError(f"peers[{i}].node_id must be non-empty")
        if pid == node_id:
            raise ConfigError(
                f"peers[{i}] has the same node_id as this node ({pid})"
            )
        if pid in seen_ids:
            raise ConfigError(f"Duplicate peer node_id: {pid}")
        seen_ids.add(pid)
        burl = str(p["base_url"]).strip().rstrip("/")
        if not (burl.startswith("http://") or burl.startswith("https://")):
            raise ConfigError(
                f"peers[{i}].base_url must start with http:// or https://"
            )
        peers.append(Peer(node_id=pid, base_url=burl))

    return NodeConfig(
        node_id=node_id,
        host=host,
        port=port,
        db_path=db_path,
        peer_secret=peer_secret,
        replication_interval_sec=repl_interval,
        peers=tuple(peers),
    )


def resolve_config_path(arg: str) -> Path:
    """Resolve a short id like 'A' to configs/node_a.json, or accept a path."""
    arg = arg.strip()
    if arg.lower().endswith(".json") or "/" in arg or "\\" in arg:
        return Path(arg)
    short = arg.lower()
    return Path("configs") / f"node_{short}.json"


def describe(cfg: NodeConfig) -> str:
    """Human-readable summary used by run_node.py."""
    lines = [
        f"Node {cfg.node_id} | listening on http://{cfg.host}:{cfg.port}",
        f"  db:     {cfg.db_path}",
        "  peers:",
    ]
    for p in cfg.peers:
        lines.append(f"          {p.node_id} -> {p.base_url}")
    lines.append(f"  repl interval: {cfg.replication_interval_sec:.1f}s")
    return "\n".join(lines)
