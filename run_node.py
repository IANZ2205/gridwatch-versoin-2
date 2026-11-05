"""GridWatch node entry point.

Usage:
    python run_node.py A                # resolves to configs/node_a.json
    python run_node.py B
    python run_node.py C
    python run_node.py path/to/custom.json

Step 2 behaviour: load + validate the config and print a summary.
The HTTP server and replication loop arrive in later steps.
"""

from __future__ import annotations

import sys

from core.config import ConfigError, describe, load_config, resolve_config_path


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
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))


