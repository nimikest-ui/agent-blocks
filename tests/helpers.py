"""
tests/helpers.py — Shared builders and drain utilities for Agent-Blocks tests.
"""
from typing import Any


def make_block_def(block_id: str, block_type: str, config: dict = None) -> dict:
    return {"id": block_id, "type": block_type, "config": config or {}}


def make_joint(
    src: str,
    tgt: str,
    joint_type: str = "pipe",
    src_port: str = "output",
    tgt_port: str = "input",
    condition: str = "",
) -> dict:
    return {
        "source": src,
        "target": tgt,
        "jointType": joint_type,
        "sourcePort": src_port,
        "targetPort": tgt_port,
        "condition": condition,
    }


def collect_events(topo: dict, timeout: float = 5.0) -> list[dict]:
    """Drain execute_topology() generator into a list (with a guard against infinite loops)."""
    import time
    from composer.executor import execute_topology

    events = []
    deadline = time.time() + timeout
    for event in execute_topology(topo):
        events.append(event)
        if time.time() > deadline:
            break
    return events


def events_of_type(events: list[dict], type_str: str) -> list[dict]:
    return [e for e in events if e.get("type") == type_str]
