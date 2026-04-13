# Architecture Overhaul — Event-Driven Execution, Port Types, Joint Logic

All three improvements are redesigned together because they form one cohesive system: **blocks fire when their inputs are ready, Joint objects route the data, port types prevent bad connections before they even run.**

## Why the Current Model Breaks

- Kahn's algorithm gives a fixed linear order. With a LOOP joint (`evaluator → llm`), the cycle nodes get appended to the end and run exactly once — no actual loop.
- The `Joint` class in `blocks/base.py` is fully defined but completely ignored by `executor.py`. All joint logic is duplicated inline.
- Port strings like `"response"` and `"query"` carry no type information — the user can wire an image block into a text block and it silently fails at runtime.

---

## Step 1 — Rewrite `execute_topology` as a Dataflow Engine (`composer/executor.py`)

Replace Kahn's sort + linear loop with a **ready-queue** model:

- Build a `required_inputs` map: for each block, collect which of its input ports have incoming joints (excluding back-edges from LOOP joints). Back-edges are identified as any joint whose target is an ancestor of its source in the DAG.
- Maintain a `data_bus: Dict[block_id, Dict[port, data]]` as before.
- A block is **ready** when all its `required_inputs` ports have data in the bus. Seed the queue with blocks that have zero required inputs (the entry blocks).
- Inner loop: pop a ready block → execute it → for each outgoing joint, call `joint.route(result)` (Step 2) → update data_bus for each target → check if any new blocks are now ready → push them to the queue.
- **LOOP handling**: After a block from a LOOP edge executes, re-check whether the loop source's ready condition is met again (it gets new data on its loopback port). Cap at `max_iterations = settings.get("loop_max_iterations", 5)`. Emit `loop_iteration` SSE events.
- Track a `loop_counter: Dict[edge_id, int]` to enforce the cap.

## Step 2 — Upgrade the `Joint` Class (`blocks/base.py`)

Add a single `route(result: BlockResult, src_port: str) -> Optional[Any]` method that:

- **PIPE / FORK / BROADCAST / BUFFER**: returns `result.data.get(src_port, result.data)` — always passes
- **SWITCH**: evaluates the condition using `simpleeval` (replacing `eval()`). Returns data if condition is truthy, `None` to block propagation. On parse error → returns `None` (fail-safe, not fail-open).
- **LOOP**: returns data, but the executor also re-queues the source block via loop counter logic.

Add `from_dict(jdef, source_block, target_block)` classmethod to construct `Joint` objects from the raw topology JSON.

## Step 3 — Integrate Joint Objects into the Executor

Replace all `if jtype == "pipe": ... elif jtype == "switch": ...` blocks with:

```python
joint = Joint.from_dict(jdef, instances[bid], instances[target_id])
out = joint.route(result, src_port)
if out is not None:
    data_bus[target_id][tgt_port] = out
```

All joint routing logic lives in one place. The executor only decides *when* to run blocks, not *how* data flows between them.

## Step 4 — Add Port Type System (`blocks/base.py`)

Add `PORT_TYPES` string constants: `"text"`, `"messages"`, `"image"`, `"command"`, `"dict"`, `"any"`.

Extend `BlockMetadata` with an optional `port_types: Dict[str, str]` field — maps port name → type. Example for `OllamaProviderBlock`:

```python
port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"}
```

Add a `COMPATIBILITY` matrix — `"text"` is compatible with `"text"`, `"any"`, `"messages"` (with auto-wrap); `"image"` is only compatible with `"image"` or `"any"`.

Update all 40 block `metadata()` methods — add `port_types` dict (can default to `{}` for blocks where `any` is fine; only strict blocks like vision/memory need explicit types).

## Step 5 — Use Port Types in Validation

**Backend (`composer/api.py` `_validate()`):** For each joint, look up `source_block.metadata().port_types.get(sourcePort)` and `target_block.metadata().port_types.get(targetPort)`. If both are specified and not compatible → emit a `"warning"` diagnostic: `"Port type mismatch: response (text) → query (command)"`.

**Frontend (`frontend/src/utils/validator.ts`):** Add equivalent check using `port_types` from the catalog — so the user sees the warning live in the UI without a backend round-trip.

## Step 6 — Emit Metrics in SSE (`composer/executor.py` + `BlockNode.tsx`)

In the `block_end` SSE event, add:

```python
"metrics": {
    "calls": block.metrics["calls"],
    "avg_latency_ms": round(block.metrics["avg_latency"] * 1000, 1),
    "success_rate": block.metrics["successes"] / max(1, block.metrics["calls"])
}
```

In `frontend/src/components/BlockNode.tsx`: listen for `block_end` events for this node ID in the store's `terminalLines`, extract the metrics, and render a small badge under the header: `12ms · ✓100%` using existing `glow-text` / `led-on` styles.

---

## Verification Checklist

- [ ] Build a 3-block LOOP topology: `WebInputBlock → OpenRouterProviderBlock → EvaluatorBlock` with a LOOP joint from `EvaluatorBlock` back to `OpenRouterProviderBlock` — confirm the router fires 2-3 times before hitting `max_iterations`
- [ ] Build a topology with mismatched ports (e.g., wire `ScreenCaptureBlock.screenshot` → `OllamaProviderBlock.messages`) — confirm warning appears in Diagnostics panel
- [ ] `python -c "from simpleeval import simple_eval; print(simple_eval('1+1'))"` — confirm simpleeval installed
- [ ] All existing topologies still work (backward compatible — `port_types: {}` means no type checking)

---

## Decisions

| Decision | Rationale |
|---|---|
| Event-driven is sync (not asyncio) | Avoids complexity; frontend's SSE streaming already handles display; true async can come later |
| `simpleeval` for SWITCH conditions | Same Python expression syntax users already use, no learning curve |
| Port types are warnings not errors | Existing topologies aren't broken, just flagged |
| `max_iterations=5` default | Prevents infinite loops without restricting legitimate multi-step refinement loops |

---

## Scope

- Significant rewrite of `composer/executor.py` (~100 lines → ~200 lines)
- Mechanical update of all 40 block `metadata()` methods to add `port_types`
- `Joint` class upgrade in `blocks/base.py`
- New validation check in `composer/api.py`
- Metrics badge in `frontend/src/components/BlockNode.tsx`
