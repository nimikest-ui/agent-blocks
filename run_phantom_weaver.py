#!/usr/bin/env python3
"""Auto-generated runner for topology: phantom_weaver"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.input.cli_input import CLIInputBlock
from blocks.processing.evaluator import EvaluatorBlock
from blocks.llm_providers import GroqProviderBlock, XAIGrokProviderBlock
from blocks.personalities import RedTeamAggressivePersonality
from blocks.vision import ScreenCaptureBlock
from blocks.browser import BrowserStealthBlock

# ── Instantiate blocks ──────────────────────────────────────────────────────
cliinputblock_36 = CLIInputBlock("cliinputblock_36", {'eof_marker': 'END', 'multiline': False, 'prompt': '>> '})
evaluatorblock_37 = EvaluatorBlock("evaluatorblock_37", {'semantic_eval': False, 'threshold': 0.7, 'weights': {}})
groqproviderblock_38 = GroqProviderBlock("groqproviderblock_38", {'max_context_tokens': 128000, 'max_tokens': 4000, 'model': 'llama-3.3-70b-versatile', 'temperature': 0.7})
xaigrokproviderblock_39 = XAIGrokProviderBlock("xaigrokproviderblock_39", {'max_tokens': 4000, 'model': 'grok-4-1-fast-non-reasoning  ($0.20 / $0.50)', 'temperature': 0.7})
redteamaggressivepersonality_40 = RedTeamAggressivePersonality("redteamaggressivepersonality_40", {'temperature': 0.7})
screencaptureblock_41 = ScreenCaptureBlock("screencaptureblock_41", {})
browserstealthblock_42 = BrowserStealthBlock("browserstealthblock_42", {'browser_type': 'chromium', 'headless': True, 'ignore_https_errors': False, 'slow_mo': 0, 'stealth_profile': 'medium', 'timeout': 30000, 'timezone': 'America/New_York', 'viewport': {'height': 800, 'width': 1280}})

# ── System prompt ────────────────────────────────────────────────────────────

# Build system prompt from personality
_pers_result = redteamaggressivepersonality_40.process({"message": ""})
system_prompt = _pers_result.data.get("prompt", "") if _pers_result.success else ""

# ── Startup ──────────────────────────────────────────────────────────────────

# CLI mode — no server needed
print("🧱 Ready — type to chat (Ctrl+C to stop)\n")

# ── Main loop ────────────────────────────────────────────────────────────────
conversation = []
try:
    while True:
        # Wait for user message
        chat_result = cliinputblock_36.process({})
        user_text = chat_result.data.get("message", "").strip()
        if not user_text:
            continue

        print(f"👤 User: {user_text}")
        conversation.append({"role": "user", "content": user_text})

        # Call LLM
        llm_result = groqproviderblock_38.process({"messages": conversation, "system_prompt": system_prompt})
        if not llm_result.success:
            error_msg = f"Error: {llm_result.error}"
            print(f"✗ {error_msg}")
            cliinputblock_36.process({"response": error_msg})
            continue

        response = llm_result.data.get("response", "")
        print(f"🤖 Agent: {response[:200]}{'...' if len(response) > 200 else ''}\n")

        # Send reply to chat UI
        conversation.append({"role": "assistant", "content": response})
        cliinputblock_36.process({"response": response})

        # Store in memory
        pass  # no memory block

except KeyboardInterrupt:
    print("\n👋 Shutting down.")
