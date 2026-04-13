#!/usr/bin/env python3
"""Auto-generated runner for topology: red_phoenix"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.input.cli_input import CLIInputBlock
from blocks.processing.evaluator import EvaluatorBlock
from blocks.llm_providers import OpenAIProviderBlock

# ── Instantiate blocks ──────────────────────────────────────────────────────
cliinputblock_1 = CLIInputBlock("cliinputblock_1", {'prompt': '> ', 'multiline': False, 'error_on_empty': True})
evaluatorblock_2 = EvaluatorBlock("evaluatorblock_2", {})
openaiproviderblock_3 = OpenAIProviderBlock("openaiproviderblock_3", {'model': 'gpt-4o-mini', 'temperature': 0.7, 'max_tokens': 2048})
browserloginblock_4 = BrowserLoginBlock("browserloginblock_4", {'headless': True, 'browser_type': 'chromium'})

# ── System prompt ────────────────────────────────────────────────────────────

system_prompt = ""

# ── Startup ──────────────────────────────────────────────────────────────────

# CLI mode — no server needed
print("🧱 Ready — type to chat (Ctrl+C to stop)\n")
print("✓ Ready — waiting for messages (Ctrl+C to stop)\n")

# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
try:
    while True:
        # Wait for user message
        chat_result = cliinputblock_1.process({})
        user_text = chat_result.data.get("message", "").strip()
        if not user_text:
            continue

        print(f"👤 User: {user_text}")
        conversation.append({"role": "user", "content": user_text})

        # Call LLM
        llm_result = openaiproviderblock_3.process({"messages": conversation, "system_prompt": system_prompt})
        if not llm_result.success:
            error_msg = f"Error: {llm_result.error}"
            print(f"✗ {error_msg}")
            cliinputblock_1.process({"response": error_msg})
            continue

        response = llm_result.data.get("response", "")
        print(f"🤖 Agent: {response[:200]}{'...' if len(response) > 200 else ''}\n")

        # Send reply to chat UI
        conversation.append({"role": "assistant", "content": response})
        cliinputblock_1.process({"response": response})

        # Store in memory
        pass  # no memory block

except KeyboardInterrupt:
    print("\n👋 Shutting down.")
