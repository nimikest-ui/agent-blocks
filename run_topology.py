#!/usr/bin/env python3
"""
run_topology.py — Run a topology YAML directly from the terminal.

Usage:
    python run_topology.py topologies/guided_1.yaml
"""
import sys, yaml
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from composer.executor import execute_topology


def main():
    if len(sys.argv) < 2:
        print("Usage: python run_topology.py <path/to/topology.yaml>")
        sys.exit(1)

    topo_path = Path(sys.argv[1])
    if not topo_path.exists():
        print(f"Error: {topo_path} not found")
        sys.exit(1)

    with open(topo_path) as f:
        topo = yaml.safe_load(f)

    print(f"\n🧱 Running topology: {topo.get('name', topo_path.stem)}\n{'─'*50}")

    for event in execute_topology(topo):
        etype = event.get("type", "")
        data  = event.get("data", {})

        if etype == "log":
            print(f"  {data.get('message', '')}")
        elif etype == "block_start":
            print(f"\n▶  {data['blockId']}")
        elif etype == "block_end":
            result = data.get("result", {})
            if isinstance(result, dict):
                msg = result.get("data", result.get("error", ""))
            else:
                msg = str(result)
            print(f"✓  {data['blockId']} → {str(msg)[:120]}")
        elif etype == "block_error":
            print(f"✗  {data['blockId']}: {data.get('error', '')}")
        elif etype == "loop_iteration":
            print(f"↻  loop {data.get('from')} → {data.get('to')}  (iter {data.get('iteration')})")
        elif etype == "joint":
            print(f"⇒  {data.get('from')} → {data.get('to')}  [{data.get('jointType','')}]")


if __name__ == "__main__":
    main()
