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
import queue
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
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #0d0d0d;
    color: #e5e5e5;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    font-size: 15px;
    height: 100dvh;
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  #header {
    width: 100%;
    padding: 14px 24px;
    border-bottom: 1px solid #1f1f1f;
    text-align: center;
    font-size: 13px;
    font-weight: 500;
    color: #666;
    letter-spacing: .5px;
    flex-shrink: 0;
  }
  #messages {
    flex: 1;
    overflow-y: auto;
    width: 100%;
    max-width: 700px;
    padding: 24px 16px 8px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    scroll-behavior: smooth;
  }
  #messages::-webkit-scrollbar { width: 4px; }
  #messages::-webkit-scrollbar-track { background: transparent; }
  #messages::-webkit-scrollbar-thumb { background: #2a2a2a; border-radius: 2px; }
  .row { display: flex; gap: 10px; align-items: flex-start; }
  .row.user { justify-content: flex-end; }
  .avatar {
    width: 28px; height: 28px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 11px; font-weight: 700; flex-shrink: 0; margin-top: 2px;
  }
  .avatar.agent { background: #1a1a2e; color: #9b8cf7; border: 1px solid #2d2749; }
  .avatar.user  { background: #1a1a1a; color: #777; border: 1px solid #282828; }
  .bubble {
    padding: 11px 15px;
    border-radius: 14px;
    line-height: 1.65;
    max-width: 580px;
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 14.5px;
  }
  .bubble.agent {
    background: #141414;
    border: 1px solid #222;
    border-bottom-left-radius: 4px;
    color: #ddd;
  }
  .bubble.user {
    background: #1b1b1b;
    border: 1px solid #2a2a2a;
    border-bottom-right-radius: 4px;
    color: #ccc;
  }
  .thinking { display: flex; gap: 5px; padding: 3px 0; align-items: center; }
  .thinking span {
    width: 7px; height: 7px; border-radius: 50%; background: #444;
    animation: blink 1.3s infinite;
  }
  .thinking span:nth-child(2) { animation-delay: .2s; }
  .thinking span:nth-child(3) { animation-delay: .4s; }
  @keyframes blink {
    0%,80%,100% { opacity:.15; transform:scale(.9); }
    40% { opacity:1; transform:scale(1); }
  }
  #inputbar {
    width: 100%;
    max-width: 700px;
    padding: 10px 16px 22px;
    flex-shrink: 0;
  }
  #inputwrap {
    display: flex;
    align-items: flex-end;
    gap: 10px;
    background: #141414;
    border: 1px solid #262626;
    border-radius: 14px;
    padding: 10px 12px;
    transition: border-color .15s;
  }
  #inputwrap:focus-within { border-color: #3a3a3a; }
  #msg {
    flex: 1;
    background: transparent;
    border: none;
    outline: none;
    color: #e5e5e5;
    font-size: 15px;
    font-family: inherit;
    resize: none;
    max-height: 160px;
    line-height: 1.5;
    overflow-y: auto;
  }
  #msg::placeholder { color: #444; }
  #sendbtn {
    background: #232323;
    border: none;
    border-radius: 8px;
    width: 32px; height: 32px;
    cursor: pointer;
    color: #777;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
    transition: background .15s, color .15s;
  }
  #sendbtn:hover:not(:disabled) { background: #333; color: #e5e5e5; }
  #sendbtn:disabled { opacity: .3; cursor: default; }
</style>
</head>
<body>
<div id="header">{{ title }}</div>
<div id="messages"></div>
<div id="inputbar">
  <div id="inputwrap">
    <textarea id="msg" rows="1" placeholder="Message {{ title }}…" autocomplete="off"></textarea>
    <button id="sendbtn" disabled title="Send (Enter)">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
        <line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>
      </svg>
    </button>
  </div>
</div>
<script>
const socket  = io({ auth: { token: '{{ auth_token }}' } });
const msgs    = document.getElementById('messages');
const inp     = document.getElementById('msg');
const btn     = document.getElementById('sendbtn');
let   waiting = false;

function scrollBottom() { msgs.scrollTop = msgs.scrollHeight; }

function addMsg(text, role) {
  const row = document.createElement('div');
  row.className = 'row ' + role;
  const av  = document.createElement('div');
  av.className = 'avatar ' + role;
  av.textContent = role === 'agent' ? 'N' : 'U';
  const bub = document.createElement('div');
  bub.className = 'bubble ' + role;
  bub.textContent = text;
  if (role === 'agent') { row.appendChild(av); row.appendChild(bub); }
  else                  { row.appendChild(bub); row.appendChild(av); }
  msgs.appendChild(row);
  scrollBottom();
}

function showThinking() {
  const row = document.createElement('div');
  row.className = 'row agent'; row.id = 'thinking-row';
  const av  = document.createElement('div');
  av.className = 'avatar agent'; av.textContent = 'N';
  const bub = document.createElement('div');
  bub.className = 'bubble agent';
  bub.innerHTML = '<div class="thinking"><span></span><span></span><span></span></div>';
  row.appendChild(av); row.appendChild(bub);
  msgs.appendChild(row);
  scrollBottom();
}

function hideThinking() {
  const el = document.getElementById('thinking-row');
  if (el) el.remove();
}

function autoResize() {
  inp.style.height = 'auto';
  inp.style.height = Math.min(inp.scrollHeight, 160) + 'px';
}

function send() {
  const t = inp.value.trim();
  if (!t || waiting) return;
  addMsg(t, 'user');
  socket.emit('operator_message', { text: t });
  inp.value = ''; inp.style.height = 'auto';
  waiting = true; btn.disabled = true;
  showThinking();
}

inp.addEventListener('input', () => { autoResize(); btn.disabled = !inp.value.trim() || waiting; });
inp.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } });
btn.addEventListener('click', send);

socket.on('agent_response', d => {
  hideThinking();
  addMsg(d.text, 'agent');
  waiting = false;
  btn.disabled = !inp.value.trim();
});

socket.on('connect', () => {
  {% if greeting %}addMsg('{{ greeting }}', 'agent');{% endif %}
  inp.focus();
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

    # ── internal state ────────────────────────────────────────────────
    _server_thread: Optional[threading.Thread] = None
    _pending_messages: List[Dict[str, Any]] = []
    _conversation: List[Dict[str, Any]] = []

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._message_queue: queue.Queue = queue.Queue()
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
            self._message_queue.put(entry)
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

        # Push agent response to browser — emit and return immediately
        response_text = inputs.get("response")
        if response_text and self._socketio:
            self._socketio.emit("agent_response", {"text": str(response_text)})
            self._conversation.append({
                "role": "agent",
                "text": str(response_text),
                "timestamp": datetime.utcnow().isoformat(),
            })
            return BlockResult(
                success=True,
                data={"message": "", "conversation_history": json.dumps(self._conversation[-20:])},
                metadata={"delivered_response": True, "server_port": self.config.get("port", 7860)},
            )

        # System prompt passthrough (stored for context)
        sys_prompt = inputs.get("system_prompt")
        if sys_prompt:
            self.state["system_prompt"] = str(sys_prompt)

        # Block until a message arrives (persistent: waits for user input)
        msg_timeout = int(self.config.get("message_timeout_s", 300))
        try:
            entry = self._message_queue.get(timeout=msg_timeout)
        except queue.Empty:
            entry = None

        # Drain any additional messages that arrived concurrently
        extra = []
        while not self._message_queue.empty():
            try:
                extra.append(self._message_queue.get_nowait())
            except queue.Empty:
                break

        messages = ([entry] + extra) if entry else []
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
