"""
composer/compiler.py — Topology → Python script compiler.

Takes a topology dict (same format as the YAML) and emits a runnable
Python script that wires up all blocks and drives the conversation loop.
"""

# Map block type name → (module_path, class_name)
BLOCK_IMPORT_MAP = {
    "ChatWebUIBlock":              ("blocks.operator",                 "ChatWebUIBlock"),
    "CLIOperatorBlock":            ("blocks.operator",                 "CLIOperatorBlock"),
    "CLIInputBlock":               ("blocks.input.cli_input",          "CLIInputBlock"),
    "WebInputBlock":               ("blocks.input.web_input",          "WebInputBlock"),
    "EducationalPersonality":      ("blocks.personalities",            "EducationalPersonality"),
    "RedTeamAggressivePersonality":("blocks.personalities",            "RedTeamAggressivePersonality"),
    "StealthyPersonality":         ("blocks.personalities",            "StealthyPersonality"),
    "BlueTeamDefensivePersonality":("blocks.personalities",            "BlueTeamDefensivePersonality"),
    "ThoroughAnalystPersonality":  ("blocks.personalities",            "ThoroughAnalystPersonality"),
    "CTFSpeedrunPersonality":      ("blocks.personalities",            "CTFSpeedrunPersonality"),
    "NimiAgentPersonality":        ("blocks.personalities",            "NimiAgentPersonality"),
    "NimiAskPersonality":          ("blocks.personalities",            "NimiAskPersonality"),
    "NimiPlanPersonality":         ("blocks.personalities",            "NimiPlanPersonality"),
    "OpenAIProviderBlock":         ("blocks.llm_providers",            "OpenAIProviderBlock"),
    "AnthropicProviderBlock":      ("blocks.llm_providers",            "AnthropicProviderBlock"),
    "GroqProviderBlock":           ("blocks.llm_providers",            "GroqProviderBlock"),
    "OllamaProviderBlock":         ("blocks.llm_providers",            "OllamaProviderBlock"),
    "XAIGrokProviderBlock":        ("blocks.llm_providers",            "XAIGrokProviderBlock"),
    "OpenRouterProviderBlock":     ("blocks.llm_providers",            "OpenRouterProviderBlock"),
    "LiteLLMProviderBlock":        ("blocks.llm_providers",            "LiteLLMProviderBlock"),
    "CopilotCLIProviderBlock":     ("blocks.llm_providers",            "CopilotCLIProviderBlock"),
    "ShellExecBlock":              ("blocks.actions.shell_exec",       "ShellExecBlock"),
    "ToolExecutorBlock":           ("blocks.actions.tool_exec",        "ToolExecutorBlock"),
    "SQLiteMemoryBlock":           ("blocks.memory",                   "SQLiteMemoryBlock"),
    "ChromaMemoryBlock":           ("blocks.memory",                   "ChromaMemoryBlock"),
    "InMemoryBlock":               ("blocks.memory",                   "InMemoryBlock"),
    "EvaluatorBlock":              ("blocks.processing.evaluator",     "EvaluatorBlock"),
    "DecomposerBlock":             ("blocks.processing.evaluator",     "DecomposerBlock"),
    "TaskClassifierBlock":         ("blocks.processing.classifier",    "TaskClassifierBlock"),
    "SmartRouterBlock":            ("blocks.processing.router",        "SmartRouterBlock"),
    "RAGBlock":                    ("blocks.retrieval",                "RAGBlock"),
    "KAGBlock":                    ("blocks.retrieval",                "KAGBlock"),
    "BrowserControlBlock":         ("blocks.browser",                  "BrowserControlBlock"),
    "BrowserLoginBlock":           ("blocks.browser",                  "BrowserLoginBlock"),
    "BrowserStealthBlock":         ("blocks.browser",                  "BrowserStealthBlock"),
    "ScreenCaptureBlock":          ("blocks.vision",                   "ScreenCaptureBlock"),
}

# Classify block roles
CHAT_UI_TYPES   = {"ChatWebUIBlock", "CLIOperatorBlock", "CLIInputBlock", "WebInputBlock"}
PERSONALITY_TYPES = {k for k in BLOCK_IMPORT_MAP if "Personality" in k}
LLM_TYPES       = {"OpenAIProviderBlock", "AnthropicProviderBlock", "GroqProviderBlock",
                   "OllamaProviderBlock", "XAIGrokProviderBlock", "OpenRouterProviderBlock",
                   "LiteLLMProviderBlock", "CopilotCLIProviderBlock"}
SHELL_TYPES     = {"ShellExecBlock", "ToolExecutorBlock"}
MEMORY_TYPES    = {"SQLiteMemoryBlock", "ChromaMemoryBlock", "InMemoryBlock"}


def compile_topology(topo: dict) -> str:
    """Return a Python script string that runs the topology."""
    blocks = topo.get("blocks", [])
    joints = topo.get("joints", [])
    name   = topo.get("name", "topology")

    # Categorise each block by role
    chat_block       = next((b for b in blocks if b["type"] in CHAT_UI_TYPES), None)
    personality_blocks = [b for b in blocks if b["type"] in PERSONALITY_TYPES]
    llm_blocks       = [b for b in blocks if b["type"] in LLM_TYPES]
    shell_blocks     = [b for b in blocks if b["type"] in SHELL_TYPES]
    memory_blocks    = [b for b in blocks if b["type"] in MEMORY_TYPES]

    # Collect imports (deduplicated by module)
    imports_by_module: dict[str, list[str]] = {}
    for b in blocks:
        btype = b["type"]
        if btype in BLOCK_IMPORT_MAP:
            mod, cls = BLOCK_IMPORT_MAP[btype]
            imports_by_module.setdefault(mod, [])
            if cls not in imports_by_module[mod]:
                imports_by_module[mod].append(cls)

    import_lines = "\n".join(
        f"from {mod} import {', '.join(classes)}"
        for mod, classes in imports_by_module.items()
    )

    # Build block instantiation lines
    inst_lines = []
    var_map = {}  # block_id → python variable name
    for b in blocks:
        bid   = b["id"]
        btype = b["type"]
        cfg   = b.get("config", {})
        var   = bid.replace("-", "_")
        var_map[bid] = var
        inst_lines.append(f'{var} = {btype}("{bid}", {repr(cfg)})')

    inst_block = "\n".join(inst_lines)

    # Determine the LLM variable (first one found)
    llm_var = var_map[llm_blocks[0]["id"]] if llm_blocks else None

    # Determine personality variable
    pers_var = var_map[personality_blocks[0]["id"]] if personality_blocks else None

    # Determine chat variable
    chat_var = var_map[chat_block["id"]] if chat_block else None
    chat_port = chat_block["config"].get("port", 7860) if chat_block else 7860

    # Determine shell variable
    shell_var = var_map[shell_blocks[0]["id"]] if shell_blocks else None

    # Memory variables
    mem_vars = [var_map[b["id"]] for b in memory_blocks]

    # Build memory store calls
    mem_store = "\n".join(
        f"        {mv}.process({{'user_input': user_text, 'agent_response': response}})"
        for mv in mem_vars
    ) or "        pass  # no memory block"

    # Build shell execution section
    if shell_var:
        shell_section = f"""
        # Extract and execute shell commands or JSON tool calls from the response
        import re, json as _json
        _tool_cmd = None
        _raw_response = response  # keep original for conversation history
        _bash_match = re.search(r'```(?:bash|sh|zsh)?\\n(.*?)```', response, re.DOTALL)
        if _bash_match:
            _tool_cmd = _bash_match.group(1).strip()
            # Strip the code block from the display response
            response = re.sub(r'```(?:bash|sh|zsh)?\\n.*?```', '', response, flags=re.DOTALL).strip()
        else:
            # JSON tool call — try full response first, then embedded JSON
            _stripped = response.strip()
            _tool_json = None
            if _stripped.startswith('{{'):
                try:
                    _obj = _json.loads(_stripped)
                    if 'tool' in _obj:
                        _tool_json = _obj
                except (_json.JSONDecodeError, ValueError):
                    pass
            if not _tool_json:
                # Look for embedded JSON tool call in mixed text+JSON
                _json_match = re.search(r'(\\{{\\s*"tool"\\s*:.*\\}})', response, re.DOTALL)
                if _json_match:
                    try:
                        _obj = _json.loads(_json_match.group(1))
                        if 'tool' in _obj:
                            _tool_json = _obj
                            # Strip the JSON from the display response
                            response = response[:_json_match.start()].strip()
                    except (_json.JSONDecodeError, ValueError):
                        pass
            if _tool_json:
                _tool_cmd = None  # let ToolExecutorBlock parse it
                shell_result = {shell_var}.process({{"response": _json.dumps(_tool_json)}})
                if shell_result.success:
                    stdout = shell_result.data.get("stdout", "")
                    _cmd_used = shell_result.data.get("command", str(_tool_json))
                    print(f"  ⚙  {{_cmd_used}}")
                    conversation.append({{"role": "assistant", "content": _raw_response}})
                    conversation.append({{"role": "user", "content": f"Tool output:\\n{{stdout}}"}})
                    followup = {llm_var}.process({{"messages": conversation, "system_prompt": system_prompt}})
                    if followup.success:
                        response = followup.data.get("response", response)
        if _tool_cmd:
            print(f"  ⚙  Running: {{_tool_cmd}}")
            shell_result = {shell_var}.process({{"command": _tool_cmd}})
            if shell_result.success:
                stdout = shell_result.data.get("stdout", "")
                conversation.append({{"role": "assistant", "content": _raw_response}})
                conversation.append({{"role": "user", "content": f"Command output:\\n{{stdout}}"}})
                followup = {llm_var}.process({{"messages": conversation, "system_prompt": system_prompt}})
                if followup.success:
                    response = followup.data.get("response", response)
"""
    else:
        shell_section = ""

    # Build personality section
    if pers_var:
        pers_section = f"""
# Build system prompt from personality
_pers_result = {pers_var}.process({{"message": ""}})
system_prompt = _pers_result.data.get("prompt", "") if _pers_result.success else ""
"""
    else:
        pers_section = '\nsystem_prompt = ""\n'

    # Build startup section for ChatWebUI
    needs_server = chat_block and chat_block["type"] == "ChatWebUIBlock"
    if needs_server:
        startup_section = f"""
# Start Chat UI
print("🧱 Starting Chat UI at http://localhost:{chat_port} ...")
{chat_var}._ensure_server()
import time
time.sleep(1.5)
print("✓ Ready — waiting for messages (Ctrl+C to stop)\\n")
"""
    elif chat_var:
        startup_section = f"""
# CLI mode — no server needed
print("🧱 Ready — type to chat (Ctrl+C to stop)\\n")
"""
    else:
        startup_section = ""

    # Build main loop body
    if chat_var and llm_var:
        loop_body = f"""\
        # Show previous response (if any) and read next message in one call
        chat_result = {chat_var}.process({{"response": _pending_response}} if _pending_response else {{}})
        _pending_response = None
        user_text = chat_result.data.get("message", "").strip()
        if chat_result.data.get("command") == "exit":
            break
        if not user_text:
            continue

        conversation.append({{"role": "user", "content": user_text}})

        # Call LLM
        llm_result = {llm_var}.process({{"messages": conversation, "system_prompt": system_prompt}})
        if not llm_result.success:
            _pending_response = f"Error: {{llm_result.error}}"
            continue

        response = llm_result.data.get("response", "")
{shell_section}
        # Queue response for display on next prompt
        conversation.append({{"role": "assistant", "content": response}})
        _pending_response = response

        # Store in memory
{mem_store}
"""
    else:
        loop_body = "        pass  # no chat/LLM blocks configured\n"

    script = f'''#!/usr/bin/env python3
"""Auto-generated runner for topology: {name}"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

{import_lines}

# ── Instantiate blocks ──────────────────────────────────────────────────────
{inst_block}

# ── System prompt ────────────────────────────────────────────────────────────
{pers_section}
# ── Startup ──────────────────────────────────────────────────────────────────
{startup_section}
# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
_pending_response = None
try:
    while True:
{loop_body}
except KeyboardInterrupt:
    print("\\n👋 Shutting down.")
'''
    return script
