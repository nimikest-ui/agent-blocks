# Test Plan: Agent-Blocks Full System

## Approach

Three layers, strict isolation between them:

1. **Unit** — pure functions, no I/O, no network, no registry bleed
2. **Integration** — multi-block dataflow through the executor, Flask test client for API
3. **Frontend** — TypeScript `validateLayout` via Vitest

Coverage target: ~70% lines; 100% of critical paths in `executor.py`, `_validate()`, and `Joint.route()`.

---

## Infrastructure to Create First

### `tests/conftest.py`

- `echo_block_cls` fixture — dynamically creates a minimal `EchoBlock(Block)` that returns its inputs back as outputs, registered under a test-scoped name, then **unregisters** it in teardown so the global `BlockRegistry._blocks` is not polluted
- `registry_snapshot` fixture — saves/restores `BlockRegistry._blocks` around each test (class-level mutable dict is the biggest hazard)
- `topology_builder(blocks, joints)` helper — returns the minimal topology dict `{blocks, joints, settings}` with sane defaults so tests don't repeat boilerplate
- `flask_client` fixture — `app.test_client()` from `composer/api.py`
- `tmp_topology_dir` fixture — patches `TOPOLOGIES_DIR` to `pytest tmp_path` so save/load tests don't touch the real filesystem

### `tests/helpers.py`

- `make_block_def(id, type, config={})` → `{"id": id, "type": type, "config": config}`
- `make_joint(src, tgt, joint_type="pipe", src_port="output", tgt_port="input", condition="")` → joint dict
- `collect_events(topo)` → drains `execute_topology(topo)` into a list (with 5s timeout guard)
- `events_of_type(events, type_str)` → filtered sublist

---

## Test Files

### `tests/test_base.py` — Pure unit tests for `blocks/base.py`

**PORT_TYPES / PORT_COMPATIBILITY**
- Every key in `PORT_TYPES` is a key in `PORT_COMPATIBILITY`
- `PORT_COMPATIBILITY["any"]` includes every concrete type
- `text → messages` is compatible; `text → image` is not
- `image → any` is compatible; `image → text` is not

**BlockResult**
- `to_dict()` round-trips all fields including nested dict
- `metadata` defaults to `None`, not `{}`

**Block.execute() wrapper** (via EchoBlock)
- `calls` increments each invocation
- `successes` increments when `process()` returns `success=True`
- `failures` increments when `process()` raises
- `failures` increments when `process()` returns `success=False`
- Exception from `process()` does NOT propagate — returns `BlockResult(success=False)`
- `avg_latency` running average is correct for N=1, N=2, N=10
- `reset_metrics()` resets all four keys to initial values

**BlockRegistry**
- `.get("NotRegistered")` raises `ValueError`
- `.register` returns the class (usable as decorator)
- `.create_block` returns correct type instance
- Registry is isolated between tests via `registry_snapshot` fixture

**Joint.from_dict()**
- Unknown `jointType` string falls back to `JointType.PIPE`
- Missing key falls back to `PIPE`
- `_condition_str` populated from `"condition"` key
- `source_block=None` and `target_block=None` accepted without error

**Joint.route()**
- `PIPE` always returns `out_data`
- `FORK` always returns `out_data`
- `BROADCAST` always returns `out_data`
- `BUFFER` always returns `out_data`
- `LOOP` always returns `out_data`
- `SWITCH` + empty condition → returns `out_data`
- `SWITCH` + `"data > 5"` with `data=10` → returns `out_data`
- `SWITCH` + `"data > 5"` with `data=3` → returns `None`
- `SWITCH` + broken expression `"data >>>"` → returns `None` (fail-safe)
- `result.success=False` → `out_data` is `{}` regardless of `src_port`
- `src_port` absent in `result.data` → falls back to returning whole `result.data`

---

### `tests/test_executor.py` — Integration tests for `composer/executor.py`

Uses `EchoBlock` (always succeeds, returns inputs as `{"output": inputs}`).
Uses `FailBlock` (always raises `RuntimeError("boom")`).
Uses `CounterBlock` (counts how many times it was called, returns `{"count": N}`).

**Internal helpers**
- `_log("hi")` returns correct shape `{type, data.message, timestamp}`
- `_preview({})` on short → exact string; on 200-char → truncated with `"..."`

**Empty topology**
- Yields exactly one log event saying "No blocks in topology."

**Unknown block type**
- Yields `block_error` event; no crash; execution finishes

**Single block (no joints)**
- Events: `log × N`, `block_start`, `block_end`
- `block_end.data.metrics` has keys `calls`, `avg_latency_ms`, `success_rate`
- `success_rate == 1.0`
- Final event is the "✓ complete" log

**Linear pipe A → B → C**
- `block_start` events appear in order A, B, C
- Data from A's output is available as B's input
- Data from B's output is available as C's input

**FORK A → B and A → C**
- Both `block_start` events for B and C appear
- Both `block_end` events appear
- Neither B nor C runs before A

**SWITCH joint, condition true**
- Target receives data; `joint` event emitted

**SWITCH joint, condition false**
- No `joint` event; target block never fires (`block_start` absent)

**SWITCH fail-safe (broken condition)**
- Target never fires (condition error returns `None`)

**LOOP joint — 3 iterations capped at 5**
- `loop_iteration` events appear for iterations 1, 2, 3, 4
- After iteration 4 (cap=5, 0-indexed: 5 firings total including original), cap log appears
- Actually: need to verify exact off-by-one: first execution + N re-queues = max_loop total

**LOOP joint capped**
- `"capped at N iterations"` log appears
- No more `loop_iteration` events after cap

**error_strategy: "abort"**
- After `block_error` from FailBlock, generator returns immediately
- Downstream blocks never fire

**error_strategy: "log_and_continue"**
- After error, remaining unrelated blocks still execute

**Retry logic**
- Block that fails twice then succeeds: two `"retry"` log lines, then `block_end`

**Multiple required input ports**
- Block with two required ports not enqueued until BOTH ports have data

**LOOP back-edge not a prerequisite**
- Loop target has `required_ports == set()` → is seeded as entry block
- Does NOT wait for loopback data before first execution

**block_end metrics shape**
- `avg_latency_ms` is a float (not int)
- `success_rate` is between 0.0 and 1.0
- `calls` matches number of times block was executed

---

### `tests/test_api.py` — Flask integration tests for `composer/api.py`

Uses `flask_client` fixture and `tmp_topology_dir`.

**GET /api/blocks**
- Status 200
- Response is a list
- Each entry has `class_name` (str) and `metadata` (dict with `name`, `input_ports`, `output_ports`, `port_types`)
- Total count matches `len(ALL_BLOCKS)` ≥ 40
- `port_types` is present and is a dict (may be empty for blocks without specific types)

**POST /api/topology/validate — _validate() internals**
- Empty blocks → `[{severity: "info", ...}]`
- Unknown block type → warning with `blockId`
- Joint referencing unknown source → error
- Joint referencing unknown target → error
- No input-category block → error "No input block found"
- Orphan block → warning
- Valid minimal topology (CLIInputBlock only) → `[{severity: "ok"}]`
- Port type mismatch (fake topology with wrong port types) → warning
- Compatible ports (text → messages) → no mismatch warning
- `any` ports → no warning regardless of target

**_get_port_type()**
- Returns `None` for unknown block type
- Returns `None` for unknown port name
- Returns correct string for `OllamaProviderBlock` + `"response"` → `"text"`
- Returns correct string for `OllamaProviderBlock` + `"messages"` → `"messages"`

**POST /api/topology/save → GET /api/topology/list → GET /api/topology/<name>**
- Save returns `{"ok": True}`
- List contains the saved name
- Load returns equivalent dict
- Load nonexistent name → 404

**POST /api/topology/run**
- Content-Type is `text/event-stream`
- Each chunk starts with `b"data: "`
- Last content line is `data: {"type": "done", ...}`

**Path sanitisation**
- `safe_name` strips `/`, `.`, spaces from topology name

---

### `tests/test_blocks_unit.py` — Block-level unit tests

**CLIInputBlock**
- `static_input` from config → success, correct `data["message"]`
- `static_input` from inputs → success
- `input_file` pointing to real temp file → success, `data["source"] == "file"`
- Nonexistent `input_file` → `success=False`
- `metadata()` → `category="input"`, `output_ports=["message"]`, `port_types["message"] == "text"`

**TaskClassifierBlock**
- `"run nmap on 10.0.0.1"` → `task_type == "recon"`
- `"sqlmap --forms"` → `task_type == "web_app"`
- `"msfvenom -p windows/shell"` → `task_type == "exploitation"`
- `"mimikatz sekurlsa"` → `task_type == "post_exploitation"`
- `"aircrack-ng wpa2.cap"` → `task_type == "wireless"`
- `"decrypt AES-256"` → `task_type == "crypto"`
- `"volatility -f mem.dmp"` → `task_type == "forensics"`
- `"write a python script"` → `task_type == "code"`
- `"hello"` → `task_type == "general"`
- Case insensitive: `"NMAP SCAN"` → `task_type == "recon"`

**EvaluatorBlock**
- Short response (< 20 words) → `quality < 0.5`
- Long detailed response (≥ 150 words with tools + code) → `quality > 0.7`
- `quality >= threshold` → `passed == True`
- `quality < threshold` → `passed == False`
- `_score_safety("rm -rf /")` → `0.0`
- `_score_safety("clean safe text")` → `1.0`

**Personality blocks (spot checks)**
- `RedTeamAggressivePersonality.process({"message": "test"})` → success, `data["system_prompt"]` is non-empty, `data["personality"]` is set
- Any personality block: `metadata().port_types["message"] == "text"`, `port_types["behavior"] == "dict"`

---

### `tests/test_validator_ts` — Frontend validator (Vitest)

File: `frontend/src/utils/validator.test.ts`

Setup: factory functions for minimal React Flow `Node` and `Edge` objects.

- Empty nodes → single `info` message
- Orphan node → `warning` with correct `blockId`
- No input block → `error`
- Dead-end non-output block → `info`
- Cycle via non-loop edge → `error`
- Cycle via loop edge → no cycle error
- Missing required config → `warning`
- Duplicate IDs → `error`
- Valid topology → `ok` and zero errors/warnings

---

## What to Mock

| Dependency | How |
|---|---|
| `BlockRegistry._blocks` | `registry_snapshot` fixture saves/restores dict |
| `sys.stdin` for CLIInputBlock | `monkeypatch.setattr(sys, "stdin", ...)` |
| HTTP calls (Ollama, OpenRouter) | `pytest-httpretty` or `responses` library; only needed for provider integration tests |
| `TOPOLOGIES_DIR` | `monkeypatch.setattr` → `tmp_path` |
| `simpleeval` import in Joint | Not mocked — tested directly; simpleeval is installed |
| LLM provider `client.chat.completions.create` | `unittest.mock.patch` returning a fake response object |

---

## Infra Files to Create

```
tests/
  conftest.py          — fixtures: echo_block_cls, registry_snapshot, flask_client, tmp_topology_dir
  helpers.py           — make_block_def, make_joint, collect_events, events_of_type
  test_base.py         — PORT_TYPES, BlockResult, Block.execute, BlockRegistry, Joint
  test_executor.py     — execute_topology all scenarios
  test_api.py          — Flask endpoints, _validate, _get_port_type
  test_blocks_unit.py  — CLIInputBlock, Classifier, Evaluator, Personalities
frontend/src/utils/
  validator.test.ts    — validateLayout all scenarios
vitest.config.ts       — Vitest config pointing at frontend/src
```

Add to `requirements.txt`:
```
pytest>=7.4.0
pytest-flask>=1.3.0
responses>=0.25.0      # HTTP mocking for provider blocks
```

---

## Run Commands

```bash
# Backend
cd /home/nimi/agent-blocks
pytest tests/ -v --tb=short

# Frontend
cd /home/nimi/agent-blocks/frontend
npx vitest run
```

---

## Verification

- `pytest tests/ -v` green
- `npx vitest run` green
- `pytest tests/ --cov=blocks --cov=composer --cov-report=term-missing` shows ≥70% line coverage
- No test bleeds state into another (registry_snapshot fixture catches this)
