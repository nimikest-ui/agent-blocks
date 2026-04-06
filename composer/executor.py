"""
composer/executor.py — Topology runtime engine.

Parses a topology dict, instantiates blocks via BlockRegistry,
wires joints, and executes in topological order.
Yields SSE-compatible event dicts for streaming to the frontend.
"""
import sys, time, traceback
from pathlib import Path
from typing import Dict, Any, Generator
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.base import Block, BlockRegistry, BlockResult, JointType


def execute_topology(topo: dict) -> Generator[dict, None, None]:
    """
    Execute a topology definition and yield SSE events.

    Events:
      {type: "log", data: {message: str}}
      {type: "block_start", data: {blockId: str}}
      {type: "block_end", data: {blockId: str, result: dict}}
      {type: "block_error", data: {blockId: str, error: str}}
      {type: "joint", data: {from: str, to: str, jointType: str}}
    """
    blocks_def = topo.get("blocks", [])
    joints_def = topo.get("joints", [])
    settings = topo.get("settings", {})

    if not blocks_def:
        yield _log("No blocks in topology.")
        return

    yield _log(f"Initializing {len(blocks_def)} blocks, {len(joints_def)} joints...")

    # ── 1. Instantiate blocks ─────────────────────────────────────────
    instances: Dict[str, Block] = {}
    for bdef in blocks_def:
        bid = bdef["id"]
        btype = bdef["type"]
        bconfig = bdef.get("config", {})
        try:
            instance = BlockRegistry.create_block(btype, bid, bconfig)
            instances[bid] = instance
            yield _log(f"  ✓ {bid} ({btype})")
        except Exception as e:
            yield _log(f"  ✗ {bid} ({btype}): {e}")
            yield {"type": "block_error", "data": {"blockId": bid, "error": str(e)}, "timestamp": time.time()}

    if not instances:
        yield _log("No blocks could be instantiated.")
        return

    # ── 2. Build adjacency graph ──────────────────────────────────────
    # adj[source_id] = [(target_id, joint_def)]
    adj: Dict[str, list] = defaultdict(list)
    in_degree: Dict[str, int] = defaultdict(int)
    for bid in instances:
        in_degree[bid] = 0

    for jdef in joints_def:
        src = jdef.get("source", "")
        tgt = jdef.get("target", "")
        if src in instances and tgt in instances:
            adj[src].append((tgt, jdef))
            in_degree[tgt] += 1

    # ── 3. Topological sort (Kahn's algorithm) ────────────────────────
    queue = deque([bid for bid in instances if in_degree[bid] == 0])
    order = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for (neighbor, _) in adj[node]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # Handle cycles: add remaining nodes at end
    remaining = [bid for bid in instances if bid not in set(order)]
    if remaining:
        yield _log(f"⚠ Cycle detected involving: {', '.join(remaining)}. Running them at end.")
        order.extend(remaining)

    yield _log(f"Execution order: {' → '.join(order)}")

    # ── 4. Execute ────────────────────────────────────────────────────
    # Data bus: block_id → {port_name → data}
    data_bus: Dict[str, Dict[str, Any]] = defaultdict(dict)
    max_retries = settings.get("max_retries", 1)
    retry_delay = settings.get("retry_delay_s", 1)

    for bid in order:
        block = instances[bid]
        yield {"type": "block_start", "data": {"blockId": bid}, "timestamp": time.time()}

        # Collect inputs from data bus
        inputs = dict(data_bus.get(bid, {}))

        # Retry logic
        result = None
        for attempt in range(max_retries):
            try:
                result = block.execute(inputs)
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    yield _log(f"  ↻ {bid} retry {attempt + 1}/{max_retries}: {e}")
                    time.sleep(retry_delay)
                else:
                    result = BlockResult(success=False, data={}, error=str(e))

        if result is None:
            result = BlockResult(success=False, data={}, error="No result produced")

        if result.success:
            yield {
                "type": "block_end",
                "data": {
                    "blockId": bid,
                    "result": {
                        "success": True,
                        "data_keys": list(result.data.keys()),
                        "preview": _preview(result.data),
                    },
                },
                "timestamp": time.time(),
            }
        else:
            yield {
                "type": "block_error",
                "data": {"blockId": bid, "error": result.error or "Unknown error"},
                "timestamp": time.time(),
            }
            error_strategy = settings.get("error_strategy", "log_and_continue")
            if error_strategy == "abort":
                yield _log(f"Aborting due to error in {bid}")
                return

        # ── 5. Propagate outputs via joints ───────────────────────────
        for (target_id, jdef) in adj[bid]:
            jtype = (jdef.get("jointType") or jdef.get("type", "pipe")).lower()
            src_port = jdef.get("sourcePort", "")
            tgt_port = jdef.get("targetPort", "")

            # Get data from result
            out_data = result.data.get(src_port, result.data) if result.success else {}

            if jtype == "pipe":
                data_bus[target_id][tgt_port] = out_data
                yield {
                    "type": "joint",
                    "data": {"from": bid, "to": target_id, "jointType": "pipe"},
                    "timestamp": time.time(),
                }

            elif jtype == "fork":
                # Same data goes to all fork targets (handled naturally by loop)
                data_bus[target_id][tgt_port] = out_data
                yield {
                    "type": "joint",
                    "data": {"from": bid, "to": target_id, "jointType": "fork"},
                    "timestamp": time.time(),
                }

            elif jtype == "switch":
                # Only propagate if condition met (simple: check if data is truthy)
                condition = jdef.get("condition", "")
                should_pass = True
                if condition:
                    try:
                        should_pass = bool(eval(condition, {"data": out_data, "result": result}))
                    except Exception:
                        should_pass = True
                if should_pass:
                    data_bus[target_id][tgt_port] = out_data
                    yield {
                        "type": "joint",
                        "data": {"from": bid, "to": target_id, "jointType": "switch", "passed": True},
                        "timestamp": time.time(),
                    }

            elif jtype == "broadcast":
                data_bus[target_id][tgt_port] = out_data
                yield {
                    "type": "joint",
                    "data": {"from": bid, "to": target_id, "jointType": "broadcast"},
                    "timestamp": time.time(),
                }

            elif jtype == "loop":
                # Re-add to execution queue (simplified: just feed back data)
                data_bus[target_id][tgt_port] = out_data
                yield {
                    "type": "joint",
                    "data": {"from": bid, "to": target_id, "jointType": "loop"},
                    "timestamp": time.time(),
                }

            elif jtype == "buffer":
                data_bus[target_id][tgt_port] = out_data
                yield {
                    "type": "joint",
                    "data": {"from": bid, "to": target_id, "jointType": "buffer"},
                    "timestamp": time.time(),
                }

    yield _log("✓ Topology execution complete.")


def _log(message: str) -> dict:
    return {"type": "log", "data": {"message": message}, "timestamp": time.time()}


def _preview(data: dict, max_len: int = 120) -> str:
    """Short text preview of result data."""
    s = str(data)
    return s[:max_len] + "..." if len(s) > max_len else s
