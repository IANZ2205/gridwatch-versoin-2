"""GridWatch node entry point."""

from __future__ import annotations

import sys

from core.config import ConfigError, describe, load_config, resolve_config_path
from core.db import Database
from core.hlc import HybridLogicalClock
from core.api import create_server
from core.replication import Replicator


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(
            "Usage: python run_node.py <A|B|C|path-to-config.json>",
            file=sys.stderr,
        )
        return 2

    cfg_path = resolve_config_path(argv[1])
    try:
        cfg = load_config(cfg_path)
    except ConfigError as exc:
        print(f"[config error] {exc}", file=sys.stderr)
        return 1

    print(describe(cfg))
    
    # 1. Initialize Database
    db = Database(cfg.db_path)
    
    # 2. Initialize HLC
    hlc = HybridLogicalClock()
    
    # 3. Start Replication Background Thread
    replicator = Replicator(cfg, db, hlc)
    replicator.start()
    
    # 4. Create and start Server
    server = create_server(cfg, db, hlc)
    print(f"\n[SERVER] Node {cfg.node_id} is running. Press Ctrl+C to stop.\n")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        replicator.stop()
        server.server_close()
        db.close()
        
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))