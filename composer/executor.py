"""
composer/executor.py — Topology runtime engine (dataflow / ready-queue model).

Replaces Kahn's topological sort with an event-driven ready-queue:
  - A block fires as soon as ALL its required input ports have data in the bus
  - LOOP joints re-execute the target up to `loop_max_iterations` times
  - Joint routing is delegated to Joint.route() — no inline if/elif chains
  - Metrics (latency, success_rate) are emitted in every `block_end` event

Events yielded:
  {type: "log",            data: {message}}
  {type: "block_start",   data: {blockId}}
  {type: "block_end",     data: {blockId, result, metrics}}
  {type: "block_error",   data: {blockId, error}}
  {type: "joint",         data: {from, to, jointType}}
  {type: "loop_iteration",data: {from, to, iteration}}
"""
import sys, time
from pathlib import Path
from typing import Dict, Any, Generator, Optional
from collections import defaultdict, deque

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.base import Block, BlockRegistry, BlockResult, Joint


def execute_topology(topo: dict) -> Generator[dict, None, None]:
    blocks_def = topo.get("blocks", [])
    joints_def = topo.get("joints", [])
    settings   = topo.get("settings", {})

    if not blocks_def:
        yield _log("No blocks in topology.")
        return

    yield _log(f"Initializing {len(blocks_def)} blocks, {len(joints_def)} joints...")

    # ── 1. Instantiate blocks ─────────────────────────────────────────────
    instances: Dict[str, Block] = {}
    for bdef in blocks_def:
        bid, btype, bconfig = bdef["id"], bdef["type"], bdef.get("config", {})
        try:
            instances[bid] = BlockRegistry.create_block(btype, bid, bconfig)
            yield _log(f"  ✓ {bid} ({btype})")
        except Exception as e:
            yield _log(f"  ✗ {bid} ({btype}): {e}")
            yield {"type": "block_error", "data": {"blockId": bid, "error": str(e)}, "timestamp": time.time()}

    if not instances:
        yield _log("No blocks could be instantiated.")
        return

    # ── 2. Build graph: adj + required_ports ─────────────────────────────
    # adj[bid] = [(target_id, jdef)]  — ALL outgoing joints
    adj: Dict[str, list] = defaultdict(list)
    # required_ports[bid] = set of targetPort names fed by non-LOOP joints;
    # a block is ready when ALL its required ports have data in data_bus
    required_ports: Dict[str, set] = {bid: set() for bid in instances}

    for jdef in joints_def:
        src = jdef.get("source", "")
        tgt = jdef.get("target", "")
        if src not in instances or tgt not in instances:
            continue
        jtype_str = (jdef.get("jointType") or jdef.get("type", "pipe")).lower()
        tgt_port  = jdef.get("targetPort", "input")
        adj[src].append((tgt, jdef))
        if jtype_str != "loop":          # LOOP back-edges are NOT prerequisites
            required_ports[tgt].add(tgt_port)

    # ── 3. Seed the ready queue with zero-prerequisite blocks ─────────────
    data_bus: Dict[str, Dict[str, Any]] = defaultdict(dict)
    executed:  set = set()
    in_queue:  set = set()
    loop_counters: Dict[str, int] = defaultdict(int)   # "src->tgt" → iteration count

    max_loop    = settings.get("loop_max_iterations", 5)
    max_retries = settings.get("max_retries", 1)
    retry_delay = settings.get("retry_delay_s", 1)

    ready: deque = deque()
    for bid in instances:
        if not required_ports[bid]:
            ready.append(bid)
            in_queue.add(bid)

    entry_ids = [b for b in instances if not required_ports[b]]
    yield _log(f"Entry blocks: {', '.join(entry_ids) or '(none — check topology)'}")

    persistent = settings.get("persistent", False)
    pass_num   = 0

    # ── 4. Dataflow execution loop (optionally persistent) ────────────────
    while True:
        pass_num += 1
        if pass_num > 1:
            # Reset state for next pass (persistent mode)
            executed.clear()
            for k in list(data_bus.keys()):
                data_bus[k].clear()
            loop_counters.clear()
            in_queue.clear()
            ready.clear()
            for bid in entry_ids:
                ready.append(bid)
                in_queue.add(bid)
            yield _log(f"↻ Persistent mode — starting pass {pass_num}...")

        while ready:
            bid   = ready.popleft()
            in_queue.discard(bid)
            block = instances[bid]

            yield {"type": "block_start", "data": {"blockId": bid}, "timestamp": time.time()}
            inputs = dict(data_bus.get(bid, {}))

            # Retry wrapper
            result: Optional[BlockResult] = None
            for attempt in range(max(1, max_retries)):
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

            executed.add(bid)

            # Emit result or error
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
                        "metrics": {
                            "calls": block.metrics["calls"],
                            "avg_latency_ms": round(block.metrics["avg_latency"] * 1000, 1),
                            "success_rate": round(
                                block.metrics["successes"] / max(1, block.metrics["calls"]), 3
                            ),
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
                if settings.get("error_strategy", "log_and_continue") == "abort":
                    yield _log(f"Aborting due to error in {bid}")
                    return

            # ── 5. Propagate via Joint.route() ────────────────────────────────
            for (target_id, jdef) in adj[bid]:
                jtype_str = (jdef.get("jointType") or jdef.get("type", "pipe")).lower()
                src_port  = jdef.get("sourcePort", "")
                tgt_port  = jdef.get("targetPort", "input")

                joint = Joint.from_dict(jdef, block, instances[target_id])
                out   = joint.route(result, src_port)

                if out is not None:
                    data_bus[target_id][tgt_port] = out
                    yield {
                        "type": "joint",
                        "data": {"from": bid, "to": target_id, "jointType": jtype_str},
                        "timestamp": time.time(),
                    }

                    if jtype_str == "loop":
                        # Re-execute loop target up to max_loop times
                        edge_key = f"{bid}->{target_id}"
                        loop_counters[edge_key] += 1
                        if loop_counters[edge_key] < max_loop:
                            yield _log(
                                f"  ↻ Loop {bid}→{target_id} "
                                f"iteration {loop_counters[edge_key]}/{max_loop}"
                            )
                            yield {
                                "type": "loop_iteration",
                                "data": {
                                    "from": bid,
                                    "to": target_id,
                                    "iteration": loop_counters[edge_key],
                                },
                                "timestamp": time.time(),
                            }
                            if target_id not in in_queue:
                                ready.appendleft(target_id)   # high-priority — run next
                                in_queue.add(target_id)
                        else:
                            yield _log(
                                f"  ⏹ Loop {bid}→{target_id} "
                                f"capped at {max_loop} iterations"
                            )
                    elif target_id not in executed and target_id not in in_queue:
                        # Forward edge: enqueue target once all required ports are satisfied
                        if all(p in data_bus[target_id] for p in required_ports[target_id]):
                            ready.append(target_id)
                            in_queue.add(target_id)

        yield _log("✓ Pass complete." if persistent else "✓ Topology execution complete.")
        if not persistent:
            break


def _log(message: str) -> dict:
    return {"type": "log", "data": {"message": message}, "timestamp": time.time()}


def _preview(data: dict, max_len: int = 120) -> str:
    """Short text preview of result data."""
    s = str(data)
    return s[:max_len] + "..." if len(s) > max_len else s
