# Validation Synchronization

Backend becomes the single source of truth. Frontend stops running its own logic and calls `POST /api/topology/validate` instead. `validator.ts` is retired.

## Current State

- `DiagnosticsPanel.tsx` line 26 calls `validateLayout(nodes, edges)` on every canvas change — purely local, no network
- `_validate()` in `api.py` line 90 has only 4 checks (orphans, no input, unknown types, bad joint refs)
- `validateTopology()` in `api.ts` line 40 already exists but is never called
- `validator.ts` has 7 checks that backend is missing: cycle detection, dead ends, missing required config, duplicate block IDs

---

## Step 1 — Expand `_validate()` in `composer/api.py`

Add the 4 checks currently only in the frontend:

- **Cycle detection** using DFS — LOOP-joint edges are exempt (check `joint.get("type") == "loop"`)
- **Dead ends** — blocks with no outgoing joints that aren't `category == "output"`
- **Missing required config fields** — iterate `config_schema` for each block, check `field["required"]` against `block["config"]`
- **Duplicate block IDs** — detect `len(block_ids) < len(blocks)`

## Step 2 — Update `DiagnosticsPanel.tsx`

- Remove `import { validateLayout }` and the `validateLayout` call
- Import `validateTopology` from `../api` and `exportTopology` from the store
- Replace the `useEffect` with a **debounced** (500ms) async call to `validateTopology(exportTopology())`
- Add a `validating` boolean state → show a `⟳ Checking...` spinner in the header while the request is in-flight
- Add a **Re-check** button in the header for manual refresh
- On fetch error (backend down): fall back to a single `{ severity: 'warning', message: 'Backend offline — validation unavailable' }` message

## Step 3 — Add pre-flight check in `TopBar.tsx` inside `handleRun`

- Before starting the SSE stream, call `validateTopology(topo)`
- If any `severity === 'error'` results:
  - Call `setDiagnostics(results)`
  - Open the diag panel (`toggleDiagnostics` if not already open)
  - Log to terminal `"[PREFLIGHT] X error(s) — fix before running"`
  - Abort the run
- Warnings are logged but do **not** block execution

## Step 4 — Delete `frontend/src/utils/validator.ts`

All logic now lives in `api.py`. Having two engines, even as a fallback, is exactly the drift problem being solved. The offline warning in Step 2 is the fallback.

---

## Verification Checklist

- [ ] Open DIAG panel → spinner briefly, then results from backend
- [ ] Edit a block while DIAG is open → debounce fires, results refresh
- [ ] Delete the only input block → error appears without clicking anything
- [ ] Hit RUN with an error present → run is blocked, DIAG panel opens
- [ ] Stop backend → DIAG shows offline fallback warning instead of crashing

---

## Decisions

| Decision | Rationale |
|---|---|
| Debounce at 500ms | Fast enough to feel live, not so aggressive it hammers the backend on every keypress |
| Errors block RUN; warnings don't | Matches existing `severity` semantics in `DiagMessage` type |
| `validator.ts` deleted entirely (not kept as fallback) | Two engines, even as fallback, is the drift problem being solved |
