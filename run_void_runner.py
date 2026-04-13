#!/usr/bin/env python3
"""Auto-generated runner for topology: void_runner"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.operator import CLIOperatorBlock
from blocks.personalities import RedTeamAggressivePersonality
from blocks.processing.classifier import TaskClassifierBlock
from blocks.actions.shell_exec import ShellExecBlock
from blocks.processing.evaluator import EvaluatorBlock
from blocks.retrieval import RAGBlock
from blocks.llm_providers import GroqProviderBlock

# ── Instantiate blocks ──────────────────────────────────────────────────────
clioperator_1 = CLIOperatorBlock("clioperator_1", {'agent_color': 'red', 'history_file': '', 'max_history': 500, 'prompt_symbol': '▶ ', 'show_timestamps': True})
redteamaggressive_2 = RedTeamAggressivePersonality("redteamaggressive_2", {'temperature': 0.7})
taskclassifier_3 = TaskClassifierBlock("taskclassifier_3", {'fallback': 'general', 'method': 'regex'})
shellexec_5 = ShellExecBlock("shellexec_5", {'capture_stderr': False, 'dry_run': False, 'env_extra': {}, 'max_output_bytes': 131072, 'shell': '/bin/zsh', 'timeout': 60})
evaluator_6 = EvaluatorBlock("evaluator_6", {'semantic_eval': False, 'threshold': 0.7, 'weights': {}})
rag_8 = RAGBlock("rag_8", {'collection_name': 'rag_context', 'model_name': 'all-MiniLM-L6-v2', 'persist_directory': './chroma_db', 'top_k': 5})
groqproviderblock_9 = GroqProviderBlock("groqproviderblock_9", {'max_context_tokens': 128000, 'max_tokens': 4000, 'model': 'llama-3.3-70b-versatile', 'temperature': 0.7})

# ── System prompt ────────────────────────────────────────────────────────────

# Build system prompt from personality
_pers_result = redteamaggressive_2.process({"message": ""})
system_prompt = _pers_result.data.get("prompt", "") if _pers_result.success else ""

# ── Startup ──────────────────────────────────────────────────────────────────

# CLI mode — no server needed
print("🧱 Ready — type to chat (Ctrl+C to stop)\n")

# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
_pending_response = None  # shown at top of next iteration
try:
    while True:
        # Show previous response (if any) and read next user message in one call
        chat_result = clioperator_1.process({"response": _pending_response} if _pending_response else {})
        _pending_response = None
        user_text = chat_result.data.get("message", "").strip()
        if chat_result.data.get("command") == "exit":
            break
        if not user_text:
            continue

        conversation.append({"role": "user", "content": user_text})

        # Call LLM
        llm_result = groqproviderblock_9.process({"messages": conversation, "system_prompt": system_prompt})
        if not llm_result.success:
            _pending_response = f"Error: {llm_result.error}"
            continue

        response = llm_result.data.get("response", "")
        _raw_response = response

        # Extract and execute shell commands or JSON tool calls from the response
        import re, json as _json
        _tool_cmd = None
        _bash_match = re.search(r'```(?:bash|sh|zsh)?\n(.*?)```', response, re.DOTALL)
        if _bash_match:
            _tool_cmd = _bash_match.group(1).strip()
            response = re.sub(r'```(?:bash|sh|zsh)?\n.*?```', '', response, flags=re.DOTALL).strip()
        else:
            _tool_json = None
            _stripped = response.strip()
            if _stripped.startswith('{'):
                try:
                    _obj = _json.loads(_stripped)
                    if 'tool' in _obj:
                        _tool_json = _obj
                except (_json.JSONDecodeError, ValueError):
                    pass
            if not _tool_json:
                _json_match = re.search(r'(\{\s*"tool"\s*:.*\})', response, re.DOTALL)
                if _json_match:
                    try:
                        _obj = _json.loads(_json_match.group(1))
                        if 'tool' in _obj:
                            _tool_json = _obj
                            response = response[:_json_match.start()].strip()
                    except (_json.JSONDecodeError, ValueError):
                        pass
            if _tool_json:
                shell_result = shellexec_5.process({"response": _json.dumps(_tool_json)})
                if shell_result.success:
                    stdout = shell_result.data.get("stdout", "")
                    _cmd_used = shell_result.data.get("command", str(_tool_json))
                    print(f"  ⚙  {_cmd_used}")
                    conversation.append({"role": "assistant", "content": _raw_response})
                    conversation.append({"role": "user", "content": f"Tool output:\n{stdout}"})
                    followup = groqproviderblock_9.process({"messages": conversation, "system_prompt": system_prompt})
                    if followup.success:
                        response = followup.data.get("response", response)
        if _tool_cmd:
            print(f"  ⚙  Running: {_tool_cmd}")
            shell_result = shellexec_5.process({"command": _tool_cmd})
            if shell_result.success:
                stdout = shell_result.data.get("stdout", "")
                conversation.append({"role": "assistant", "content": _raw_response})
                conversation.append({"role": "user", "content": f"Command output:\n{stdout}"})
                followup = groqproviderblock_9.process({"messages": conversation, "system_prompt": system_prompt})
                if followup.success:
                    response = followup.data.get("response", response)

        # Queue response for display on next prompt
        conversation.append({"role": "assistant", "content": response})
        _pending_response = response

        # Store in memory
        pass  # no memory block

except KeyboardInterrupt:
    print("\n👋 Shutting down.")
