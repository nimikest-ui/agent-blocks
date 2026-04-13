"""
composer/api.py — Flask REST API for the Agent Blocks visual composer.

Endpoints:
  GET  /api/blocks              → list all available block classes + metadata
  POST /api/topology/validate   → validate a topology JSON
  POST /api/topology/run        → execute topology (SSE stream)
  POST /api/topology/save       → persist topology YAML
  GET  /api/topology/list       → list saved topologies
  GET  /api/topology/<name>     → load a saved topology
"""
import sys, os, json, time, traceback, subprocess
from pathlib import Path
from typing import Optional, Dict

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import yaml
import requests as http_requests

# ── Import blocks ─────────────────────────────────────────────────────────
from blocks import ALL_BLOCKS, BlockRegistry, BlockMetadata
from blocks.base import Block

app = Flask(__name__)
CORS(app)

TOPOLOGIES_DIR = PROJECT_ROOT / "topologies"
TOPOLOGIES_DIR.mkdir(exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# GET /api/blocks — full catalog with metadata
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/blocks", methods=["GET"])
def list_blocks():
    catalog = []
    for cls in ALL_BLOCKS:
        try:
            instance = cls.__new__(cls)
            instance.block_id = "__meta__"
            instance.config = {}
            instance.inputs = {}
            instance.outputs = {}
            instance.state = {}
            instance.metrics = {}
            meta: BlockMetadata = instance.metadata()
            catalog.append({
                "class_name": cls.__name__,
                "metadata": {
                    "name": meta.name,
                    "category": meta.category,
                    "description": meta.description,
                    "input_ports": meta.input_ports,
                    "output_ports": meta.output_ports,
                    "config_schema": meta.config_schema,
                    "icon": meta.icon,
                    "color": meta.color,
                    "port_types": meta.port_types or {},
                },
            })
        except Exception as e:
            # Skip blocks that fail to produce metadata
            catalog.append({
                "class_name": cls.__name__,
                "metadata": {
                    "name": cls.__name__,
                    "category": "unknown",
                    "description": f"(metadata unavailable: {e})",
                    "input_ports": [],
                    "output_ports": [],
                    "config_schema": {},
                    "icon": "📦",
                    "color": "#4A90E2",
                },
            })
    return jsonify(catalog)


# ═══════════════════════════════════════════════════════════════════════════
# POST /api/topology/validate — structural validation
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/validate", methods=["POST"])
def validate_topology():
    topo = request.get_json(force=True)
    diags = _validate(topo)
    return jsonify(diags)


def _validate(topo: dict) -> list:
    """Return list of {severity, message, blockId?, suggestion?}."""
    diags = []
    blocks = topo.get("blocks", [])
    joints = topo.get("joints", [])

    if not blocks:
        diags.append({"severity": "info", "message": "Topology has no blocks."})
        return diags

    block_ids = {b["id"] for b in blocks}
    block_types = {b["id"]: b["type"] for b in blocks}
    known_types = set(BlockRegistry.list_blocks())

    # Check unknown block types
    for b in blocks:
        if b["type"] not in known_types:
            diags.append({
                "severity": "warning",
                "message": f'Unknown block type "{b["type"]}"',
                "blockId": b["id"],
                "suggestion": "This block type is not registered. Check spelling.",
            })

    # Check joint references
    for j in joints:
        jid = j.get("id", "")
        if j.get("source") not in block_ids:
            diags.append({
                "severity": "error",
                "message": f'Joint references unknown source "{j.get("source")}"',
                "jointId": jid,
                "fix": "remove_joint",
            })
        if j.get("target") not in block_ids:
            diags.append({
                "severity": "error",
                "message": f'Joint references unknown target "{j.get("target")}"',
                "jointId": jid,
                "fix": "remove_joint",
            })

    # Check for input block
    has_input = any(
        _is_category(b["type"], "input", known_types) for b in blocks
    )
    if not has_input:
        diags.append({
            "severity": "error",
            "message": "No input block found",
            "suggestion": "Add CLIInputBlock or WebInputBlock.",
        })

    # Duplicate block IDs
    block_id_list = [b["id"] for b in blocks]
    seen_ids: Dict[str, int] = {}
    for bid in block_id_list:
        seen_ids[bid] = seen_ids.get(bid, 0) + 1
    for bid, count in seen_ids.items():
        if count > 1:
            diags.append({
                "severity": "error",
                "message": f'Duplicate block ID: "{bid}" appears {count} times',
                "blockId": bid,
            })

    # Orphans
    connected = set()
    for j in joints:
        connected.add(j.get("source"))
        connected.add(j.get("target"))
    for b in blocks:
        if b["id"] not in connected:
            diags.append({
                "severity": "warning",
                "message": "Orphan block with no connections",
                "blockId": b["id"],
                "fix": "remove_block",
            })

    # Dead ends — blocks with no outgoing joints that aren't output/memory/retrieval
    has_outgoing = {j.get("source") for j in joints if j.get("source")}
    dead_end_exempt = {"output", "memory", "retrieval"}
    for b in blocks:
        if b["id"] in connected and b["id"] not in has_outgoing:
            cat = _get_category(b["type"], known_types)
            if cat not in dead_end_exempt:
                diags.append({
                    "severity": "info",
                    "message": "Block has no outgoing connections",
                    "blockId": b["id"],
                    "suggestion": "This block's output goes nowhere. Connect it or mark it as an endpoint.",
                })

    # Cycle detection (DFS) — LOOP joints are exempt
    # Build adjacency with joint IDs so we can identify the back-edge
    adj_no_loop: Dict[str, list] = {b["id"]: [] for b in blocks}
    edge_lookup: Dict[str, str] = {}  # "src->tgt" -> joint id
    for j in joints:
        src, tgt = j.get("source", ""), j.get("target", "")
        jtype = (j.get("jointType") or j.get("type", "pipe")).lower()
        if src in adj_no_loop and tgt in block_ids and jtype != "loop":
            adj_no_loop[src].append(tgt)
            edge_lookup[f"{src}->{tgt}"] = j.get("id", "")

    visited_dfs: set = set()
    rec_stack: set = set()
    cycle_edges: list = []  # collect (src, tgt) back-edges

    def _find_cycles(node: str) -> None:
        visited_dfs.add(node)
        rec_stack.add(node)
        for neighbor in adj_no_loop.get(node, []):
            if neighbor not in visited_dfs:
                _find_cycles(neighbor)
            elif neighbor in rec_stack:
                cycle_edges.append((node, neighbor))
        rec_stack.discard(node)

    for bid in adj_no_loop:
        if bid not in visited_dfs:
            _find_cycles(bid)

    for src, tgt in cycle_edges:
        jid = edge_lookup.get(f"{src}->{tgt}", "")
        diags.append({
            "severity": "error",
            "message": f"Cycle: {src} → {tgt} (not a LOOP joint)",
            "jointId": jid,
            "blockId": src,
            "suggestion": "Convert to a LOOP joint for intentional loops, or remove the pipe.",
            "fix": "make_loop",
        })

    # Missing required config fields
    for b in blocks:
        btype = b["type"]
        if btype not in known_types:
            continue
        try:
            cls = BlockRegistry.get(btype)
            inst = cls.__new__(cls)
            inst.block_id = "__check__"
            inst.config = {}
            inst.inputs = {}
            inst.outputs = {}
            inst.state = {}
            inst.metrics = {}
            schema = inst.metadata().config_schema
            user_config = b.get("config", {})
            for key, field_def in schema.items():
                if isinstance(field_def, dict) and field_def.get("required"):
                    val = user_config.get(key)
                    if val is None or val == "":
                        diags.append({
                            "severity": "warning",
                            "message": f'Missing required config "{key}"',
                            "blockId": b["id"],
                            "suggestion": f'Set a value for "{key}" in the config panel.',
                            "fix": "focus_config",
                        })
        except Exception:
            pass

    # Port type compatibility
    for j in joints:
        src_id   = j.get("source", "")
        tgt_id   = j.get("target", "")
        src_port = j.get("sourcePort", "")
        tgt_port = j.get("targetPort", "")
        if src_id not in block_ids or tgt_id not in block_ids:
            continue
        src_ptype = _get_port_type(block_types.get(src_id, ""), src_port, known_types)
        tgt_ptype = _get_port_type(block_types.get(tgt_id, ""), tgt_port, known_types)
        if src_ptype and tgt_ptype:
            from blocks.base import PORT_COMPATIBILITY
            if tgt_ptype not in PORT_COMPATIBILITY.get(src_ptype, set()):
                jid = j.get("id", "")
                diags.append({
                    "severity": "warning",
                    "message": f"Port type mismatch: {src_port} ({src_ptype}) → {tgt_port} ({tgt_ptype})",
                    "blockId": src_id,
                    "jointId": jid,
                    "suggestion": f"Source outputs '{src_ptype}' but target expects '{tgt_ptype}'.",
                    "fix": "remove_joint",
                })

    if not diags:
        diags.append({"severity": "ok", "message": "Topology is valid."})

    return diags


def _get_port_type(block_type: str, port_name: str, known: set) -> Optional[str]:
    """Return the port type string for a given block type and port name, or None."""
    if not block_type or block_type not in known or not port_name:
        return None
    try:
        cls = BlockRegistry.get(block_type)
        inst = cls.__new__(cls)
        inst.block_id = "__check__"
        inst.config = {}
        inst.inputs = {}
        inst.outputs = {}
        inst.state = {}
        inst.metrics = {}
        port_types = getattr(inst.metadata(), "port_types", None) or {}
        return port_types.get(port_name)
    except Exception:
        return None


def _is_category(block_type: str, category: str, known: set) -> bool:
    return _get_category(block_type, known) == category


def _get_category(block_type: str, known: set) -> str:
    if block_type not in known:
        return ""
    try:
        cls = BlockRegistry.get(block_type)
        inst = cls.__new__(cls)
        inst.block_id = "__check__"
        inst.config = {}
        inst.inputs = {}
        inst.outputs = {}
        inst.state = {}
        inst.metrics = {}
        return inst.metadata().category
    except Exception:
        return ""


# ═══════════════════════════════════════════════════════════════════════════
# POST /api/topology/run — execute with SSE streaming
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/run", methods=["POST"])
def run_topology():
    topo = request.get_json(force=True)

    def generate():
        try:
            from composer.executor import execute_topology
            for event in execute_topology(topo):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'block_error', 'data': {'error': str(e)}})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'data': {}})}\n\n"

    return Response(generate(), mimetype="text/event-stream")


# ═══════════════════════════════════════════════════════════════════════════
# POST /api/topology/run-terminal — save YAML and spawn a new terminal
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/run-terminal", methods=["POST"])
def run_topology_terminal():
    topo = request.get_json(force=True)
    name = topo.get("name", "untitled")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    path = TOPOLOGIES_DIR / f"{safe_name}.yaml"

    # Kill any previous run of this topology (same script name)
    subprocess.run(["pkill", "-f", f"run_{safe_name}.py"], capture_output=True)

    # Kill anything holding the ChatWebUI port
    chat_port = None
    for b in topo.get("blocks", []):
        if b.get("type") == "ChatWebUIBlock":
            chat_port = b.get("config", {}).get("port", 7860)
            break
    if chat_port:
        subprocess.run(f"lsof -ti:{chat_port} | xargs kill -9 2>/dev/null || true",
                       shell=True, capture_output=True)

    import time as _time
    _time.sleep(0.5)

    # Save the topology YAML
    with open(path, "w") as f:
        yaml.dump(topo, f, default_flow_style=False, allow_unicode=True, width=120)

    # Compile a fresh Python runner script from the current topology
    from composer.compiler import compile_topology
    script_path = PROJECT_ROOT / f"run_{safe_name}.py"
    script_path.write_text(compile_topology(topo))

    venv_python = PROJECT_ROOT / ".venv" / "bin" / "python"
    if venv_python.exists():
        # Verify the venv actually has our dependencies
        check = subprocess.run([str(venv_python), "-c", "import flask"], capture_output=True)
        python = str(venv_python) if check.returncode == 0 else sys.executable
    else:
        python = sys.executable

    import os as _os
    env = _os.environ.copy()

    # Detect whether topology uses a CLI block (needs interactive terminal)
    CLI_BLOCK_TYPES = {"CLIInputBlock", "CLIOperatorBlock"}
    has_cli_block = any(b.get("type") in CLI_BLOCK_TYPES for b in topo.get("blocks", []))

    if has_cli_block:
        # CLI topology — must run in an interactive terminal with stdin/stdout
        display = env.get("DISPLAY", "")
        run_cmd = f"cd {PROJECT_ROOT} && {python} {script_path}; echo; echo '[Topology exited — press Enter to close]'; read"
        launched = False
        if display:
            for term, args in [
                ("qterminal", ["qterminal", "-e", "bash", "-c", run_cmd]),
                ("gnome-terminal", ["gnome-terminal", "--", "bash", "-c", run_cmd]),
                ("xterm", ["xterm", "-e", "bash", "-c", run_cmd]),
            ]:
                if subprocess.run(["which", term], capture_output=True).returncode == 0:
                    proc = subprocess.Popen(args, start_new_session=True, env=env)
                    launched = True
                    break
        if not launched:
            # No GUI terminal — fall back to running in a tmux/screen session
            if subprocess.run(["which", "tmux"], capture_output=True).returncode == 0:
                proc = subprocess.Popen(
                    ["tmux", "new-window", f"cd {PROJECT_ROOT} && {python} {script_path}"],
                    start_new_session=True, env=env,
                )
                launched = True
        if not launched:
            return jsonify({"ok": False, "error": "CLI topology requires a terminal emulator (qterminal, gnome-terminal, xterm, or tmux). None found."}), 500
        log_path = script_path  # no log file for interactive mode
    else:
        # Web UI / non-interactive topology — run as daemon, tail log
        log_path = PROJECT_ROOT / f"run_{safe_name}.log"
        with open(log_path, "w") as logf:
            proc = subprocess.Popen(
                [python, str(script_path)],
                stdout=logf, stderr=logf,
                start_new_session=True,
                cwd=str(PROJECT_ROOT),
                env=env,
            )

        # Try to open a terminal tailing the log (best-effort, non-blocking)
        display = env.get("DISPLAY", "")
        if display:
            tail_cmd = f"tail -f {log_path}"
            for term, args in [
                ("qterminal", ["qterminal", "-e", "bash", "-c", tail_cmd]),
                ("gnome-terminal", ["gnome-terminal", "--", "bash", "-c", tail_cmd]),
                ("xterm", ["xterm", "-e", "bash", "-c", tail_cmd]),
            ]:
                if subprocess.run(["which", term], capture_output=True).returncode == 0:
                    subprocess.Popen(args, start_new_session=True, env=env)
                    break

    return jsonify({"ok": True, "pid": proc.pid, "log": str(log_path), "script": str(script_path)})


# ═══════════════════════════════════════════════════════════════════════════
# POST /api/topology/save — persist to YAML
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/save", methods=["POST"])
def save_topology():
    topo = request.get_json(force=True)
    name = topo.get("name", "untitled")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    path = TOPOLOGIES_DIR / f"{safe_name}.yaml"
    with open(path, "w") as f:
        yaml.dump(topo, f, default_flow_style=False, allow_unicode=True, width=120)
    return jsonify({"ok": True, "path": str(path)})


# ═══════════════════════════════════════════════════════════════════════════
# GET /api/topology/list — list saved topologies
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/list", methods=["GET"])
def list_topologies():
    files = sorted(TOPOLOGIES_DIR.glob("*.yaml"))
    return jsonify([f.stem for f in files])


# ═══════════════════════════════════════════════════════════════════════════
# GET /api/topology/<name> — load a saved topology
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/topology/<name>", methods=["GET"])
def get_topology(name: str):
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    path = TOPOLOGIES_DIR / f"{safe_name}.yaml"
    if not path.exists():
        return jsonify({"error": f"Topology '{name}' not found"}), 404
    with open(path) as f:
        topo = yaml.safe_load(f)
    return jsonify(topo)


# ═══════════════════════════════════════════════════════════════════════════
# GET /api/ollama/models — proxy to local Ollama for model list
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/ollama/models", methods=["GET"])
def ollama_models():
    try:
        r = http_requests.get("http://localhost:11434/api/tags", timeout=5)
        r.raise_for_status()
        models = r.json().get("models", [])
        result = []
        for m in models:
            name = m.get("name", "")
            size_bytes = m.get("size", 0)
            size_gb = round(size_bytes / (1024 ** 3), 1) if size_bytes else 0
            details = m.get("details", {})
            family = details.get("family", "")
            params = details.get("parameter_size", "")
            quant = details.get("quantization_level", "")
            label = name
            if params:
                label += f"  ({params}"
                if quant:
                    label += f", {quant}"
                label += f", {size_gb}GB)"
            elif size_gb:
                label += f"  ({size_gb}GB)"
            result.append({"name": name, "label": label, "family": family})
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e), "models": []}), 502


# ═══════════════════════════════════════════════════════════════════════════
# GET /api/openrouter/models — fetch free models from OpenRouter
# ═══════════════════════════════════════════════════════════════════════════
@app.route("/api/openrouter/models", methods=["GET"])
def openrouter_models():
    try:
        r = http_requests.get("https://openrouter.ai/api/v1/models", timeout=10)
        r.raise_for_status()
        all_models = r.json().get("data", [])
        free = []
        for m in all_models:
            pricing = m.get("pricing", {})
            prompt_price = str(pricing.get("prompt", "1"))
            completion_price = str(pricing.get("completion", "1"))
            if prompt_price == "0" and completion_price == "0":
                model_id = m.get("id", "")
                model_name = m.get("name", model_id)
                ctx = m.get("context_length", 0)
                label = model_name
                if ctx:
                    label += f"  ({ctx // 1000}k ctx)"
                free.append({"id": model_id, "name": model_name, "label": label})
        free.sort(key=lambda x: x["name"])
        return jsonify(free)
    except Exception as e:
        return jsonify({"error": str(e), "models": []}), 502


# ═══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("🧱 Agent Blocks API — http://localhost:1111")
    app.run(host="0.0.0.0", port=1111, debug=False, threaded=True)
