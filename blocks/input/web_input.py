"""
Web Input Block - Accepts messages via HTTP POST or WebSocket.
Designed to integrate with the Composer frontend and REST clients.
"""
import json
import threading
from typing import Dict, Any
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


@BlockRegistry.register
class WebInputBlock(Block):
    """
    Receives user messages from HTTP POST /input or a queued WebSocket frame.

    Config options:
        host         : str  - Bind host (default: "0.0.0.0")
        port         : int  - Port (default: 5001)
        endpoint     : str  - Path (default: "/input")
        auth_token   : str  - Optional Bearer token check
        queue_mode   : bool - If True, block until a message arrives in the queue
    
    When queue_mode=False the block is driven by passing `message` directly
    in inputs (useful for driving from another block or test harness).
    """

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._queue: "queue.Queue" = None
        self._server_thread = None

    # ------------------------------------------------------------------
    # Queue-mode server (optional — only started if queue_mode=True)
    # ------------------------------------------------------------------
    def _ensure_server(self):
        if self._queue is not None:
            return
        import queue as q
        self._queue = q.Queue()

        host = self.config.get("host", "0.0.0.0")
        port = self.config.get("port", 5001)
        endpoint = self.config.get("endpoint", "/input")
        auth_token = self.config.get("auth_token")
        block_queue = self._queue  # closure

        try:
            from flask import Flask, request, jsonify
        except ImportError:
            raise ImportError("flask not installed: pip install flask")

        app = Flask(f"web_input_{self.block_id}")

        @app.post(endpoint)
        def receive():
            if auth_token:
                bearer = request.headers.get("Authorization", "")
                if bearer != f"Bearer {auth_token}":
                    return jsonify({"error": "Unauthorized"}), 401
            payload = request.get_json(force=True, silent=True) or {}
            message = payload.get("message", "")
            if not message:
                return jsonify({"error": "No 'message' field"}), 400
            block_queue.put({"message": message, "payload": payload})
            return jsonify({"status": "queued"})

        def _run():
            app.run(host=host, port=port, debug=False, use_reloader=False)

        self._server_thread = threading.Thread(target=_run, daemon=True)
        self._server_thread.start()

    # ------------------------------------------------------------------
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        # Pass-through mode: message already provided
        if "message" in inputs:
            msg = inputs["message"]
            return BlockResult(
                success=True,
                data={"message": msg, "source": "passthrough"},
                metadata={"char_count": len(msg)},
            )

        # Queue mode: block until HTTP message arrives
        if self.config.get("queue_mode", False):
            self._ensure_server()
            timeout = self.config.get("timeout", 60)
            try:
                item = self._queue.get(timeout=timeout)
                msg = item["message"]
                return BlockResult(
                    success=True,
                    data={"message": msg, "source": "http", "raw_payload": item["payload"]},
                    metadata={"char_count": len(msg)},
                )
            except Exception:
                return BlockResult(success=False, data={}, error="Timeout waiting for web input")

        return BlockResult(success=False, data={}, error="No message in inputs and queue_mode=False")

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="WebInputBlock",
            category="input",
            description="HTTP/WebSocket input block for composer frontend and REST clients",
            input_ports=["message"],
            output_ports=["message"],
            config_schema={
                "host": {"type": "string", "default": "0.0.0.0"},
                "port": {"type": "integer", "default": 5001},
                "endpoint": {"type": "string", "default": "/input"},
                "auth_token": {"type": "string", "required": False},
                "queue_mode": {"type": "boolean", "default": False},
                "timeout": {"type": "integer", "default": 60},
            },
            icon="🌐",
            color="#0EA5E9",
            port_types={"message": "text"},
        )
