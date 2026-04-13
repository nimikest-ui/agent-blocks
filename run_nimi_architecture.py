#!/usr/bin/env python3
"""Auto-generated runner for topology: nimi_architecture"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.llm_providers import GroqProviderBlock
from blocks.actions.tool_exec import ToolExecutorBlock
from blocks.processing.evaluator import EvaluatorBlock
from blocks.personalities import RedTeamAggressivePersonality
from blocks.operator import CLIOperatorBlock

# ── Instantiate blocks ──────────────────────────────────────────────────────
groq_llm = GroqProviderBlock("groq_llm", {'api_key': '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', 'max_context_tokens': 128000, 'max_tokens': 4000, 'model': 'moonshotai/kimi-k2-instruct', 'temperature': 0.7})
tool_runner = ToolExecutorBlock("tool_runner", {})
evaluator = EvaluatorBlock("evaluator", {'criteria': ['Was the question answered completely?', 'Were the right tools used?', 'Is the response concise and actionable?'], 'score_threshold': 0.75})
redteamaggressivepersonality_6 = RedTeamAggressivePersonality("redteamaggressivepersonality_6", {'temperature': 0.7})
clioperatorblock_9 = CLIOperatorBlock("clioperatorblock_9", {'agent_color': 'green', 'history_file': '', 'max_history': 500, 'prompt_symbol': '▶ ', 'show_timestamps': True})

# ── System prompt ────────────────────────────────────────────────────────────

# Build system prompt from personality
_pers_result = redteamaggressivepersonality_6.process({"message": ""})
system_prompt = _pers_result.data.get("prompt", "") if _pers_result.success else ""

# ── Startup ──────────────────────────────────────────────────────────────────

# CLI mode — no server needed
print("🧱 Ready — type to chat (Ctrl+C to stop)\n")

# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
_pending_response = None
try:
    while True:
        # Show previous response (if any) and read next message in one call
        chat_result = clioperatorblock_9.process({"response": _pending_response} if _pending_response else {})
        _pending_response = None
        user_text = chat_result.data.get("message", "").strip()
        if chat_result.data.get("command") == "exit":
            break
        if not user_text:
            continue

        conversation.append({"role": "user", "content": user_text})

        # Call LLM
        llm_result = groq_llm.process({"messages": conversation, "system_prompt": system_prompt})
        if not llm_result.success:
            _pending_response = f"Error: {llm_result.error}"
            continue

        response = llm_result.data.get("response", "")

        # Extract and execute shell commands or JSON tool calls from the response
        import re, json as _json
        _tool_cmd = None
        _raw_response = response  # keep original for conversation history
        _bash_match = re.search(r'```(?:bash|sh|zsh)?\n(.*?)```', response, re.DOTALL)
        if _bash_match:
            _tool_cmd = _bash_match.group(1).strip()
            # Strip the code block from the display response
            response = re.sub(r'```(?:bash|sh|zsh)?\n.*?```', '', response, flags=re.DOTALL).strip()
        else:
            # JSON tool call — try full response first, then embedded JSON
            _stripped = response.strip()
            _tool_json = None
            if _stripped.startswith('{'):
                try:
                    _obj = _json.loads(_stripped)
                    if 'tool' in _obj:
                        _tool_json = _obj
                except (_json.JSONDecodeError, ValueError):
                    pass
            if not _tool_json:
                # Look for embedded JSON tool call in mixed text+JSON
                _json_match = re.search(r'(\{\s*"tool"\s*:.*\})', response, re.DOTALL)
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
                shell_result = tool_runner.process({"response": _json.dumps(_tool_json)})
                if shell_result.success:
                    stdout = shell_result.data.get("stdout", "")
                    _cmd_used = shell_result.data.get("command", str(_tool_json))
                    print(f"  ⚙  {_cmd_used}")
                    conversation.append({"role": "assistant", "content": _raw_response})
                    conversation.append({"role": "user", "content": f"Tool output:\n{stdout}"})
                    followup = groq_llm.process({"messages": conversation, "system_prompt": system_prompt})
                    if followup.success:
                        response = followup.data.get("response", response)
        if _tool_cmd:
            print(f"  ⚙  Running: {_tool_cmd}")
            shell_result = tool_runner.process({"command": _tool_cmd})
            if shell_result.success:
                stdout = shell_result.data.get("stdout", "")
                conversation.append({"role": "assistant", "content": _raw_response})
                conversation.append({"role": "user", "content": f"Command output:\n{stdout}"})
                followup = groq_llm.process({"messages": conversation, "system_prompt": system_prompt})
                if followup.success:
                    response = followup.data.get("response", response)

        # Queue response for display on next prompt
        conversation.append({"role": "assistant", "content": response})
        _pending_response = response

        # Store in memory
        pass  # no memory block

except KeyboardInterrupt:
    print("\n👋 Shutting down.")
