"""
blocks/operator.py — Operator interface blocks.

Provide bidirectional communication between a human operator and the agent
topology. Two flavours:

  • ChatWebUIBlock  — browser-based chat via Flask-SocketIO (WebSocket)
  • CLIOperatorBlock — rich terminal chat via prompt_toolkit
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from blocks.base import Block, BlockMetadata, BlockRegistry, BlockResult


# ═══════════════════════════════════════════════════════════════════════════
#  ChatWebUIBlock
# ═══════════════════════════════════════════════════════════════════════════

_CHAT_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{{ title }}</title>
<script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>
<style>
  :root {
    --bg: {{ '#0a0a0a' if theme == 'terminal' else '#1e1e2e' if theme == 'dark' else '#f8f9fa' }};
    --fg: {{ '#00ff41' if theme == 'terminal' else '#cdd6f4' if theme == 'dark' else '#1e1e2e' }};
    --accent: {{ '#00ff41' if theme == 'terminal' else '#89b4fa' if theme == 'dark' else '#1e66f5' }};
    --input-bg: {{ '#111' if theme == 'terminal' else '#313244' if theme == 'dark' else '#e6e9ef' }};
    --bubble-user: {{ '#003300' if theme == 'terminal' else '#313244' if theme == 'dark' else '#dce0e8' }};
    --bubble-agent: {{ '#001a00' if theme == 'terminal' else '#1e1e2e' if theme == 'dark' else '#eff1f5' }};
    --font: {{ "'Courier New', monospace" if theme == 'terminal' else "'Inter', system-ui, sans-serif" }};
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { background: var(--bg); color: var(--fg); font-family: var(--font);
         height: 100vh; display: flex; flex-direction: column; }
  #header { padding: 12px 16px; border-bottom: 1px solid var(--accent);
            font-size: 1.1em; font-weight: 700; letter-spacing: .5px; color: var(--accent); }
  #messages { flex: 1; overflow-y: auto; padding: 16px; display: flex;
              flex-direction: column; gap: 10px; }
  .msg { max-width: 75%; padding: 10px 14px; border-radius: 12px;
         line-height: 1.5; white-space: pre-wrap; word-break: break-word; font-size: .95em; }
  .msg.user { align-self: flex-end; background: var(--bubble-user); border: 1px solid var(--accent); }
  .msg.agent { align-self: flex-start; background: var(--bubble-agent); border: 1px solid #555; }
  .msg .ts { display: block; font-size: .7em; opacity: .5; margin-top: 4px; }
  #inputbar { display: flex; gap: 8px; padding: 12px 16px; border-top: 1px solid var(--accent); }
  #inputbar input { flex: 1; background: var(--input-bg); border: 1px solid var(--accent);
                    color: var(--fg); padding: 10px 14px; border-radius: 8px; font-size: 1em;
                    font-family: var(--font); outline: none; }
  #inputbar button { background: var(--accent); border: none; color: var(--bg);
                     padding: 10px 20px; border-radius: 8px; font-weight: 700;
                     cursor: pointer; font-family: var(--font); font-size: 1em; }
  #inputbar button:hover { opacity: .85; }
  {{ "body { text-shadow: 0 0 5px var(--accent); }" if theme == 'terminal' else "" }}
</style>
</head>
<body>
<div id="header">{{ title }}</div>
<div id="messages"></div>
<div id="inputbar">
  <input id="msg" placeholder="Type your message…" autocomplete="off"/>
  <button onclick="send()">Send</button>
</div>
<script>
const socket = io({ auth: { token: '{{ auth_token }}' } });
const msgs = document.getElementById('messages');
const inp  = document.getElementById('msg');
function ts() { return new Date().toLocaleTimeString(); }
function addMsg(text, role) {
  const d = document.createElement('div');
  d.className = 'msg ' + role;
  d.innerHTML = text + '<span class="ts">' + ts() + '</span>';
  msgs.appendChild(d);
  msgs.scrollTop = msgs.scrollHeight;
}
function send() {
  const t = inp.value.trim();
  if (!t) return;
  addMsg(t, 'user');
  socket.emit('operator_message', { text: t });
  inp.value = '';
}
inp.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
socket.on('agent_response', d => addMsg(d.text, 'agent'));
socket.on('system_info',    d => addMsg('⚙ ' + d.text, 'agent'));
socket.on('connect', () => {
  {% if greeting %} addMsg('{{ greeting }}', 'agent'); {% endif %}
});
</script>
</body>
</html>
"""


@BlockRegistry.register
class ChatWebUIBlock(Block):
    """
    Browser-based chat interface between operator and agent.

    Launches a lightweight Flask-SocketIO server that serves a chat page.
    The operator types messages in the browser; messages flow out through
    the `message` output port.  Agent replies arrive on the `response`
    input port and are pushed back to the browser via WebSocket.

    Config keys:
        port           (int)   – HTTP port                 (default 7860)
        host           (str)   – Bind address               (default "127.0.0.1")
        title          (str)   – Page title                 (default "Agent Chat")
        theme          (str)   – "terminal" | "dark" | "light"
        auth_token     (str)   – Optional bearer token
        history_size   (int)   – Max conversation turns kept (default 100)
        system_greeting(str)   – First message shown on connect
    """

    # ── internal state (instance-level; see __init__) ────────────────
    _server_thread: Optional[threading.Thread] = None
    _pending_messages: Optional[List[Dict[str, Any]]] = None
    _conversation: Optional[List[Dict[str, Any]]] = None

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._pending_messages: List[Dict[str, Any]] = []
        self._conversation: List[Dict[str, Any]] = []
        self._socketio = None
        self._app = None
        self._server_running = False

    # ── metadata ──────────────────────────────────────────────────────
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="Chat Web UI",
            category="input",
            description=(
                "Browser-based chat: Flask-SocketIO server for operator↔agent "
                "conversation with WebSocket push."
            ),
            input_ports=["response", "system_prompt"],
            output_ports=["message", "conversation_history"],
            config_schema={
                "port":            {"type": "integer", "default": 7860},
                "host":            {"type": "string",  "default": "127.0.0.1"},
                "title":           {"type": "string",  "default": "Agent Chat"},
                "theme":           {"type": "string",  "default": "terminal",
                                    "enum": ["terminal", "dark", "light"]},
                "auth_token":      {"type": "string",  "default": ""},
                "history_size":    {"type": "integer", "default": 100},
                "system_greeting": {"type": "string",  "default": "🟢 Agent online. How can I help?"},
            },
            icon="💬",
            color="#7C3AED",
            port_types={"response": "text", "system_prompt": "text", "message": "text", "conversation_history": "messages"},
        )

    # ── server bootstrap ──────────────────────────────────────────────
    def _ensure_server(self) -> None:
        """Start the Flask-SocketIO server on first call (idempotent)."""
        if self._server_running:
            return

        try:
            from flask import Flask, render_template_string
            from flask_socketio import SocketIO, emit
        except ImportError as exc:
            raise RuntimeError(
                "ChatWebUIBlock requires flask-socketio. "
                "Install with: pip install flask-socketio"
            ) from exc

        port       = int(self.config.get("port", 7860))
        host       = self.config.get("host", "127.0.0.1")
        title      = self.config.get("title", "Agent Chat")
        theme      = self.config.get("theme", "terminal")
        auth_token = self.config.get("auth_token", "")
        greeting   = self.config.get("system_greeting",
                                     "🟢 Agent online. How can I help?")

        app = Flask(__name__)
        app.config["SECRET_KEY"] = os.urandom(24).hex()
        sio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

        self._app = app
        self._socketio = sio

        @app.route("/")
        def index():
            return render_template_string(
                _CHAT_HTML,
                title=title,
                theme=theme,
                auth_token=auth_token,
                greeting=greeting,
            )

        @app.route("/health")
        def health():
            return {"status": "ok", "block_id": self.block_id}

        @sio.on("operator_message")
        def handle_message(data):
            text = data.get("text", "").strip()
            if not text:
                return
            entry = {
                "role": "operator",
                "text": text,
                "timestamp": datetime.utcnow().isoformat(),
            }
            self._conversation.append(entry)
            self._pending_messages.append(entry)
            # Trim conversation history
            max_hist = int(self.config.get("history_size", 100))
            if len(self._conversation) > max_hist:
                self._conversation = self._conversation[-max_hist:]

        def run_server():
            sio.run(app, host=host, port=port, allow_unsafe_werkzeug=True)

        self._server_thread = threading.Thread(
            target=run_server, daemon=True, name=f"ChatWebUI-{self.block_id}"
        )
        self._server_thread.start()
        self._server_running = True

    # ── process ───────────────────────────────────────────────────────
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        """
        Dual-mode:
          • When called with 'response' input → push agent reply to browser
          • Always returns any pending operator messages via output ports
        """
        self._ensure_server()

        # Push agent response to browser
        response_text = inputs.get("response")
        if response_text and self._socketio:
            self._socketio.emit("agent_response", {"text": str(response_text)})
            self._conversation.append({
                "role": "agent",
                "text": str(response_text),
                "timestamp": datetime.utcnow().isoformat(),
            })

        # System prompt passthrough (stored for context)
        sys_prompt = inputs.get("system_prompt")
        if sys_prompt:
            self.state["system_prompt"] = str(sys_prompt)

        # Collect pending operator messages
        messages = list(self._pending_messages)
        self._pending_messages.clear()

        # If no pending messages, wait briefly for one (poll)
        if not messages:
            time.sleep(0.2)
            messages = list(self._pending_messages)
            self._pending_messages.clear()

        combined = "\n".join(m["text"] for m in messages) if messages else ""

        return BlockResult(
            success=True,
            data={
                "message": combined,
                "conversation_history": json.dumps(self._conversation[-20:]),
            },
            metadata={
                "message_count": len(messages),
                "total_conversation_turns": len(self._conversation),
                "server_port": self.config.get("port", 7860),
            },
        )


# ═══════════════════════════════════════════════════════════════════════════
#  CLIOperatorBlock
# ═══════════════════════════════════════════════════════════════════════════

@BlockRegistry.register
class CLIOperatorBlock(Block):
    """
    Rich terminal chat for operator↔agent communication.

    Uses prompt_toolkit for coloured, history-aware input.  Supports
    slash commands:
        /help     – show available commands
        /clear    – clear screen
        /history  – print conversation history
        /export   – dump history to JSON file
        /exit     – signal topology shutdown

    Config keys:
        prompt_symbol   (str)  – Prompt prefix               (default "▶ ")
        agent_color     (str)  – ANSI colour for agent text   (default "green")
        history_file    (str)  – Path for readline history    (default "")
        max_history     (int)  – Max history entries           (default 500)
        show_timestamps (bool) – Prefix messages with time    (default True)
    """

    _COLORS = {
        "green":   "\033[92m",
        "cyan":    "\033[96m",
        "yellow":  "\033[93m",
        "red":     "\033[91m",
        "magenta": "\033[95m",
        "blue":    "\033[94m",
        "white":   "\033[97m",
    }
    _RESET  = "\033[0m"
    _BOLD   = "\033[1m"
    _DIM    = "\033[2m"

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._conversation: List[Dict[str, Any]] = []
        self._session = None
        self._should_exit = False

    # ── metadata ──────────────────────────────────────────────────────
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="CLI Operator",
            category="input",
            description=(
                "Rich terminal chat interface with prompt_toolkit: "
                "coloured output, slash commands, history support."
            ),
            input_ports=["response", "system_prompt"],
            output_ports=["message", "command"],
            config_schema={
                "prompt_symbol":   {"type": "string",  "default": "▶ "},
                "agent_color":     {"type": "string",  "default": "green",
                                    "enum": ["green", "cyan", "yellow", "red",
                                             "magenta", "blue", "white"]},
                "history_file":    {"type": "string",  "default": ""},
                "max_history":     {"type": "integer", "default": 500},
                "show_timestamps": {"type": "boolean", "default": True},
            },
            icon="🖥️",
            color="#1E293B",
            port_types={"response": "text", "system_prompt": "text", "message": "text", "command": "command"},
        )

    # ── helpers ───────────────────────────────────────────────────────
    def _ts(self) -> str:
        if self.config.get("show_timestamps", True):
            return f"{self._DIM}[{datetime.now().strftime('%H:%M:%S')}]{self._RESET} "
        return ""

    def _agent_colour(self) -> str:
        name = self.config.get("agent_color", "green")
        return self._COLORS.get(name, self._COLORS["green"])

    def _print_agent(self, text: str) -> None:
        clr = self._agent_colour()
        print(f"{self._ts()}{clr}{self._BOLD}agent ▸{self._RESET} {clr}{text}{self._RESET}")

    def _print_system(self, text: str) -> None:
        print(f"{self._ts()}{self._DIM}system ▸ {text}{self._RESET}")

    # ── slash commands ────────────────────────────────────────────────
    def _handle_slash(self, text: str) -> Optional[str]:
        """Handle slash command. Returns command name or None."""
        parts = text.strip().split(maxsplit=1)
        cmd = parts[0].lower()

        if cmd == "/help":
            print(f"\n{self._BOLD}Available commands:{self._RESET}")
            for c, desc in [
                ("/help",    "Show this help message"),
                ("/clear",   "Clear terminal screen"),
                ("/history", "Print conversation history"),
                ("/export",  "Export history to JSON file"),
                ("/exit",    "Signal topology shutdown"),
            ]:
                print(f"  {self._COLORS['cyan']}{c:<12}{self._RESET}{desc}")
            print()
            return "help"

        if cmd == "/clear":
            os.system("clear" if os.name != "nt" else "cls")
            return "clear"

        if cmd == "/history":
            if not self._conversation:
                self._print_system("No conversation history yet.")
            else:
                print(f"\n{self._BOLD}Conversation ({len(self._conversation)} turns):{self._RESET}")
                for entry in self._conversation:
                    role = entry["role"]
                    clr = self._agent_colour() if role == "agent" else self._COLORS["cyan"]
                    ts = entry.get("timestamp", "")
                    print(f"  {self._DIM}{ts}{self._RESET} {clr}{role}:{self._RESET} {entry['text'][:120]}")
                print()
            return "history"

        if cmd == "/export":
            path = parts[1] if len(parts) > 1 else f"chat_export_{int(time.time())}.json"
            with open(path, "w") as f:
                json.dump(self._conversation, f, indent=2, default=str)
            self._print_system(f"Exported {len(self._conversation)} turns → {path}")
            return "export"

        if cmd == "/exit":
            self._should_exit = True
            self._print_system("Shutdown signal sent.")
            return "exit"

        self._print_system(f"Unknown command: {cmd}  (try /help)")
        return None

    # ── process ───────────────────────────────────────────────────────
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        """
        1. Print agent response (if any).
        2. Read operator input from terminal.
        3. Handle slash commands or return message.
        """
        # Display agent response
        response_text = inputs.get("response")
        if response_text:
            self._print_agent(str(response_text))
            self._conversation.append({
                "role": "agent",
                "text": str(response_text),
                "timestamp": datetime.now().isoformat(),
            })

        # System prompt
        sys_prompt = inputs.get("system_prompt")
        if sys_prompt and "system_prompt" not in self.state:
            self.state["system_prompt"] = str(sys_prompt)
            self._print_system(f"System prompt loaded ({len(str(sys_prompt))} chars)")

        # Check for exit
        if self._should_exit:
            return BlockResult(
                success=True,
                data={"message": "", "command": "exit"},
                metadata={"exit": True},
            )

        # Read operator input
        prompt_symbol = self.config.get("prompt_symbol", "▶ ")
        try:
            # Try prompt_toolkit first for rich features
            from prompt_toolkit import PromptSession
            from prompt_toolkit.history import FileHistory, InMemoryHistory

            if self._session is None:
                hist_file = self.config.get("history_file", "")
                history = FileHistory(hist_file) if hist_file else InMemoryHistory()
                self._session = PromptSession(history=history)

            user_input = self._session.prompt(
                f"{self._COLORS['cyan']}{prompt_symbol}{self._RESET}"
            )
        except ImportError:
            # Fallback to basic input
            user_input = input(f"{prompt_symbol}")
        except (EOFError, KeyboardInterrupt):
            self._should_exit = True
            return BlockResult(
                success=True,
                data={"message": "", "command": "exit"},
                metadata={"exit": True},
            )

        user_input = user_input.strip()
        if not user_input:
            return BlockResult(
                success=True,
                data={"message": "", "command": ""},
                metadata={"empty": True},
            )

        # Slash commands
        if user_input.startswith("/"):
            cmd = self._handle_slash(user_input)
            return BlockResult(
                success=True,
                data={"message": "", "command": cmd or ""},
                metadata={"slash_command": True},
            )

        # Normal message
        self._conversation.append({
            "role": "operator",
            "text": user_input,
            "timestamp": datetime.now().isoformat(),
        })
        max_hist = int(self.config.get("max_history", 500))
        if len(self._conversation) > max_hist:
            self._conversation = self._conversation[-max_hist:]

        return BlockResult(
            success=True,
            data={"message": user_input, "command": ""},
            metadata={
                "conversation_turns": len(self._conversation),
            },
        )
