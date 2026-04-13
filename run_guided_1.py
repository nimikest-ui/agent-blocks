#!/usr/bin/env python3
"""Auto-generated runner for topology: guided_1"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.operator import ChatWebUIBlock
from blocks.memory import SQLiteMemoryBlock
from blocks.actions.shell_exec import ShellExecBlock
from blocks.llm_providers import GroqProviderBlock
from blocks.personalities import RedTeamAggressivePersonality
from blocks.processing.evaluator import EvaluatorBlock
from blocks.actions.tool_exec import ToolExecutorBlock

# ── Instantiate blocks ──────────────────────────────────────────────────────
chatwebuiblock_1 = ChatWebUIBlock("chatwebuiblock_1", {'auth_token': '', 'history_size': 100, 'host': '127.0.0.1', 'port': 7860, 'system_greeting': '🟢 Agent online. How can I help?', 'theme': 'terminal', 'title': 'Agent Chat'})
sqlitememoryblock_3 = SQLiteMemoryBlock("sqlitememoryblock_3", {'action': 'query', 'database_path': './agent_memory.db'})
shellexecblock_5 = ShellExecBlock("shellexecblock_5", {'capture_stderr': False, 'dry_run': False, 'env_extra': {}, 'max_output_bytes': 131072, 'shell': '/bin/zsh', 'timeout': 60})
groqproviderblock_6 = GroqProviderBlock("groqproviderblock_6", {'api_key': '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', 'max_context_tokens': 128000, 'max_tokens': 4000, 'model': 'llama-3.3-70b-versatile', 'temperature': 0.7})
redteamaggressivepersonality_7 = RedTeamAggressivePersonality("redteamaggressivepersonality_7", {'temperature': 0.7})
evaluatorblock_9 = EvaluatorBlock("evaluatorblock_9", {'semantic_eval': False, 'threshold': 0.7, 'weights': {}})
toolexecutorblock_11 = ToolExecutorBlock("toolexecutorblock_11", {'allowed_tools': 'all', 'confirmation_required': False, 'dry_run': False, 'max_output_bytes': 65536, 'shell': False, 'timeout': 120})

# ── System prompt ────────────────────────────────────────────────────────────

# Build system prompt from personality
_pers_result = redteamaggressivepersonality_7.process({"message": ""})
system_prompt = _pers_result.data.get("prompt", "") if _pers_result.success else ""

# ── Startup ──────────────────────────────────────────────────────────────────

# Start Chat UI
print("🧱 Starting Chat UI at http://localhost:7860 ...")
chatwebuiblock_1._ensure_server()
import time
time.sleep(1.5)
print("✓ Ready — waiting for messages (Ctrl+C to stop)\n")

# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
try:
    while True:
        # Wait for user message
        chat_result = chatwebuiblock_1.process({})
        user_text = chat_result.data.get("message", "").strip()
        if not user_text:
            continue

        print(f"👤 User: {user_text}")
        conversation.append({"role": "user", "content": user_text})

        # Call LLM
        llm_result = groqproviderblock_6.process({"messages": conversation, "system_prompt": system_prompt})
        if not llm_result.success:
            error_msg = f"Error: {llm_result.error}"
            print(f"✗ {error_msg}")
            chatwebuiblock_1.process({"response": error_msg})
            continue

        response = llm_result.data.get("response", "")
        print(f"🤖 Agent: {response[:200]}{'...' if len(response) > 200 else ''}\n")

        # Execute shell commands or JSON tool calls embedded in the response
        import re, json as _json
        _tool_cmd = None
        _bash_match = re.search(r'```(?:bash|sh|zsh)?\n(.*?)```', response, re.DOTALL)
        if _bash_match:
            _tool_cmd = _bash_match.group(1).strip()
        else:
            # JSON tool call: {"tool": "nmap", "args": {"target": "127.0.0.1"}}
            _stripped = response.strip()
            if _stripped.startswith('{') and _stripped.endswith('}'):
                try:
                    _obj = _json.loads(_stripped)
                    if 'tool' in _obj:
                        _tool_cmd = None  # let ToolExecutorBlock parse it
                        shell_result = shellexecblock_5.process({"response": _stripped})
                        if shell_result.success:
                            stdout = shell_result.data.get("stdout", "")
                            _cmd_used = shell_result.data.get("command", _stripped)
                            print(f"  ⚙  {_cmd_used}")
                            conversation.append({"role": "assistant", "content": response})
                            conversation.append({"role": "user", "content": f"Tool output:\n{stdout}"})                            
                            followup = groqproviderblock_6.process({"messages": conversation, "system_prompt": system_prompt})
                            if followup.success:
                                response = followup.data.get("response", response)
                except (_json.JSONDecodeError, ValueError):
                    pass
        if _tool_cmd:
            print(f"  ⚙  Running: {_tool_cmd}")
            shell_result = shellexecblock_5.process({"command": _tool_cmd})
            if shell_result.success:
                stdout = shell_result.data.get("stdout", "")
                conversation.append({"role": "assistant", "content": response})
                conversation.append({"role": "user", "content": f"Command output:\n{stdout}"})
                followup = groqproviderblock_6.process({"messages": conversation, "system_prompt": system_prompt})
                if followup.success:
                    response = followup.data.get("response", response)

        # Send reply to chat UI
        conversation.append({"role": "assistant", "content": response})
        chatwebuiblock_1.process({"response": response})

        # Store in memory
        sqlitememoryblock_3.process({'user_input': user_text, 'agent_response': response})

except KeyboardInterrupt:
    print("\n👋 Shutting down.")
