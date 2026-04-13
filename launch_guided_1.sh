#!/bin/bash
cd /home/nimi/ai-agents/agent-blocks
echo "🧱 Starting topology: guided_1"
echo "─────────────────────────────────────"
/home/nimi/ai-agents/agent-blocks/.venv/bin/python /home/nimi/ai-agents/agent-blocks/run_guided_1.py
EC=$?
if [ $EC -ne 0 ]; then
    echo ""
    echo "❌ Process exited with code $EC"
    echo "Press Enter to close..."
    read
fi
