"""
BrowserLoggerBlock — records every automation session to SQLite.
Captures request/response pairs, actions, screenshots, and exports
HAR files and Jinja2 HTML reports.
"""
import logging
import json
import time
import os
import sqlite3
from typing import Dict, Any, Optional
from datetime import datetime
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

log = logging.getLogger(__name__)

# ── HTML report template ────────────────────────────────────────────────────
_REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Browser Session Report — {{ session_id }}</title>
<style>
  body{font-family:system-ui,sans-serif;margin:0;background:#0f172a;color:#e2e8f0}
  header{background:#1e293b;padding:1.5rem 2rem;border-bottom:1px solid #334155}
  h1{margin:0;font-size:1.4rem;color:#f1f5f9}
  .meta{color:#94a3b8;font-size:.875rem;margin-top:.5rem}
  .container{max-width:1200px;margin:0 auto;padding:2rem}
  section{background:#1e293b;border-radius:.75rem;padding:1.5rem;margin-bottom:1.5rem;border:1px solid #334155}
  h2{color:#7dd3fc;margin-top:0;font-size:1rem;text-transform:uppercase;letter-spacing:.05em}
  table{width:100%;border-collapse:collapse;font-size:.8rem}
  th{background:#0f172a;color:#94a3b8;padding:.6rem 1rem;text-align:left;font-weight:500}
  td{padding:.5rem 1rem;border-bottom:1px solid #1e293b}
  tr:hover td{background:#0f172a}
  .badge{display:inline-block;padding:.15rem .5rem;border-radius:.25rem;font-size:.7rem;font-weight:600}
  .ok{background:#064e3b;color:#6ee7b7}.err{background:#7f1d1d;color:#fca5a5}
  .act{background:#1e3a5f;color:#93c5fd}
  pre{overflow:auto;max-height:200px;background:#0f172a;border:1px solid #334155;padding:1rem;border-radius:.5rem;font-size:.75rem;color:#a5f3fc}
  .screenshot img{max-width:100%;border:1px solid #334155;border-radius:.5rem;margin-top:.5rem}
  .stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:1rem}
  .stat{text-align:center;background:#0f172a;padding:1rem;border-radius:.5rem}
  .stat-val{font-size:2rem;font-weight:700;color:#7dd3fc}
  .stat-lbl{font-size:.75rem;color:#64748b;margin-top:.25rem}
</style>
</head>
<body>
<header>
  <h1>🌐 Browser Session: {{ session_id }}</h1>
  <div class="meta">Started {{ started_at }} &bull; Duration {{ duration_s }}s &bull; Generated {{ generated }}</div>
</header>
<div class="container">
  <section>
    <h2>Summary</h2>
    <div class="stats-grid">
      <div class="stat"><div class="stat-val">{{ total_requests }}</div><div class="stat-lbl">Requests</div></div>
      <div class="stat"><div class="stat-val">{{ total_actions }}</div><div class="stat-lbl">Actions</div></div>
      <div class="stat"><div class="stat-val">{{ total_screenshots }}</div><div class="stat-lbl">Screenshots</div></div>
      <div class="stat"><div class="stat-val">{{ error_count }}</div><div class="stat-lbl">Errors</div></div>
    </div>
  </section>

  {% if screenshots %}
  <section class="screenshot">
    <h2>Screenshots (latest {{ screenshots|length }})</h2>
    {% for s in screenshots %}
    <div><small style="color:#64748b">{{ s.timestamp }} — {{ s.label }}</small>
    {% if s.path %}<br><img src="{{ s.path }}" alt="{{ s.label }}">{% endif %}</div>
    {% endfor %}
  </section>
  {% endif %}

  <section>
    <h2>Actions</h2>
    <table>
      <tr><th>#</th><th>Time</th><th>Action</th><th>Selector / URL</th><th>Result</th></tr>
      {% for a in actions %}
      <tr>
        <td>{{ loop.index }}</td>
        <td>{{ a.timestamp }}</td>
        <td><span class="badge act">{{ a.action_type }}</span></td>
        <td style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ a.target }}</td>
        <td><span class="badge {{ 'ok' if a.success else 'err' }}">{{ 'OK' if a.success else 'FAIL' }}</span></td>
      </tr>
      {% endfor %}
    </table>
  </section>

  <section>
    <h2>Network Requests ({{ total_requests }})</h2>
    <table>
      <tr><th>Method</th><th>URL</th><th>Status</th><th>Type</th><th>Duration</th></tr>
      {% for r in requests %}
      <tr>
        <td>{{ r.method }}</td>
        <td style="max-width:400px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.7rem">{{ r.url }}</td>
        <td><span class="badge {{ 'ok' if r.status and r.status < 400 else 'err' }}">{{ r.status or '—' }}</span></td>
        <td style="color:#94a3b8">{{ r.resource_type }}</td>
        <td>{{ r.duration_ms }}ms</td>
      </tr>
      {% endfor %}
    </table>
  </section>

  {% if errors %}
  <section>
    <h2>Errors</h2>
    {% for e in errors %}
    <pre>{{ e.message }}</pre>
    {% endfor %}
  </section>
  {% endif %}
</div>
</body>
</html>"""


# ============================================================================
# BrowserLoggerBlock
# ============================================================================

@BlockRegistry.register
class BrowserLoggerBlock(Block):
    """SQLite-backed browser session logger with HAR export and HTML report generation."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._db_path = self.config.get("db_path", "/tmp/browser_sessions.db")
        self._current_session: Optional[str] = None
        self._ensure_schema()

    # ------------------------------------------------------------------
    # DB helpers
    # ------------------------------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self):
        with self._conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                started_at TEXT,
                finished_at TEXT,
                goal TEXT,
                metadata TEXT
            );
            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                action_type TEXT,
                target TEXT,
                params TEXT,
                success INTEGER,
                error TEXT
            );
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                method TEXT,
                url TEXT,
                resource_type TEXT,
                request_headers TEXT,
                post_data TEXT,
                status INTEGER,
                response_headers TEXT,
                body_size INTEGER,
                duration_ms INTEGER
            );
            CREATE TABLE IF NOT EXISTS screenshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                path TEXT,
                label TEXT,
                base64_data TEXT
            );
            CREATE TABLE IF NOT EXISTS console_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                level TEXT,
                message TEXT
            );
            CREATE TABLE IF NOT EXISTS errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp TEXT,
                message TEXT
            );
            """)

    def _now(self) -> str:
        return datetime.utcnow().isoformat(timespec="milliseconds") + "Z"

    # ------------------------------------------------------------------
    # Process
    # ------------------------------------------------------------------
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "start_session")
        try:
            d = {
                "start_session":   self._start_session,
                "end_session":     self._end_session,
                "log_action":      self._log_action,
                "log_request":     self._log_request,
                "log_screenshot":  self._log_screenshot,
                "log_console":     self._log_console,
                "log_error":       self._log_error,
                "get_session_stats":self._get_session_stats,
                "list_sessions":   self._list_sessions,
                "export_har":      self._export_har,
                "export_report":   self._export_report,
                "delete_session":  self._delete_session,
                "attach_to_browser":self._attach_to_browser,
            }
            return d.get(action, lambda i: BlockResult(success=False, data={}, error=f"Unknown action: {action}"))(inputs)
        except Exception as e:
            log.error(f"BrowserLoggerBlock [{action}] error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _start_session(self, inputs: Dict[str, Any]) -> BlockResult:
        import uuid
        session_id = inputs.get("session_id") or f"session_{uuid.uuid4().hex[:8]}"
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO sessions VALUES (?,?,NULL,?,?)",
                      (session_id, self._now(), inputs.get("goal", ""), json.dumps(inputs.get("metadata", {}))))
        self._current_session = session_id
        return BlockResult(success=True, data={"session_id": session_id})

    def _end_session(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("UPDATE sessions SET finished_at=? WHERE id=?", (self._now(), sid))
        self._current_session = None
        return BlockResult(success=True, data={"session_id": sid, "ended_at": self._now()})

    def _log_action(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("INSERT INTO actions (session_id,timestamp,action_type,target,params,success,error) VALUES (?,?,?,?,?,?,?)",
                      (sid, self._now(), inputs.get("action_type",""), inputs.get("target",""),
                       json.dumps(inputs.get("params", {})), int(inputs.get("success", True)), inputs.get("error","")))
        return BlockResult(success=True, data={"logged": "action"})

    def _log_request(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("INSERT INTO requests (session_id,timestamp,method,url,resource_type,request_headers,post_data,status,response_headers,body_size,duration_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (sid, self._now(), inputs.get("method","GET"), inputs.get("url",""),
                       inputs.get("resource_type",""), json.dumps(inputs.get("request_headers",{})),
                       inputs.get("post_data",""), inputs.get("status"), json.dumps(inputs.get("response_headers",{})),
                       inputs.get("body_size",0), inputs.get("duration_ms",0)))
        return BlockResult(success=True, data={"logged": "request"})

    def _log_screenshot(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("INSERT INTO screenshots (session_id,timestamp,path,label,base64_data) VALUES (?,?,?,?,?)",
                      (sid, self._now(), inputs.get("path",""), inputs.get("label","screenshot"), inputs.get("base64_data","")))
        return BlockResult(success=True, data={"logged": "screenshot"})

    def _log_console(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("INSERT INTO console_logs (session_id,timestamp,level,message) VALUES (?,?,?,?)",
                      (sid, self._now(), inputs.get("level","log"), inputs.get("message","")))
        return BlockResult(success=True, data={"logged": "console"})

    def _log_error(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            c.execute("INSERT INTO errors (session_id,timestamp,message) VALUES (?,?,?)",
                      (sid, self._now(), inputs.get("message","")))
        return BlockResult(success=True, data={"logged": "error"})

    def _get_session_stats(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        with self._conn() as c:
            session = dict(c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone() or {})
            total_req = c.execute("SELECT COUNT(*) FROM requests WHERE session_id=?", (sid,)).fetchone()[0]
            total_act = c.execute("SELECT COUNT(*) FROM actions WHERE session_id=?", (sid,)).fetchone()[0]
            total_ss = c.execute("SELECT COUNT(*) FROM screenshots WHERE session_id=?", (sid,)).fetchone()[0]
            errors = c.execute("SELECT COUNT(*) FROM errors WHERE session_id=?", (sid,)).fetchone()[0]
        return BlockResult(success=True, data={"session": session, "requests": total_req,
                                               "actions": total_act, "screenshots": total_ss, "errors": errors})

    def _list_sessions(self, inputs: Dict[str, Any]) -> BlockResult:
        with self._conn() as c:
            rows = c.execute("SELECT id, started_at, finished_at, goal FROM sessions ORDER BY started_at DESC LIMIT 50").fetchall()
        return BlockResult(success=True, data={"sessions": [dict(r) for r in rows]})

    def _delete_session(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", "")
        with self._conn() as c:
            for table in ("sessions", "actions", "requests", "screenshots", "console_logs", "errors"):
                c.execute(f"DELETE FROM {table} WHERE {'id' if table == 'sessions' else 'session_id'}=?", (sid,))
        return BlockResult(success=True, data={"deleted": sid})

    # ------------------------------------------------------------------
    # HAR Export
    # ------------------------------------------------------------------
    def _export_har(self, inputs: Dict[str, Any]) -> BlockResult:
        sid = inputs.get("session_id", self._current_session)
        out_path = inputs.get("output_path", f"/tmp/{sid}.har")
        with self._conn() as c:
            session_row = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
            reqs = c.execute("SELECT * FROM requests WHERE session_id=? ORDER BY timestamp", (sid,)).fetchall()
        entries = []
        for r in reqs:
            r = dict(r)
            req_headers = [{"name": k, "value": v} for k, v in json.loads(r.get("request_headers") or "{}").items()]
            resp_headers = [{"name": k, "value": v} for k, v in json.loads(r.get("response_headers") or "{}").items()]
            entries.append({
                "startedDateTime": r.get("timestamp", ""),
                "time": r.get("duration_ms", 0),
                "request": {"method": r.get("method",""), "url": r.get("url",""),
                             "headers": req_headers, "postData": {"text": r.get("post_data","")} if r.get("post_data") else None},
                "response": {"status": r.get("status",0), "headers": resp_headers,
                             "content": {"size": r.get("body_size",0), "mimeType": ""}},
                "timings": {"send": 0, "wait": r.get("duration_ms",0), "receive": 0},
            })
        session_started = dict(session_row or {}).get("started_at", self._now())
        har = {"log": {"version": "1.2", "creator": {"name": "agent-blocks", "version": "1.0"},
                        "pages": [{"id": sid, "title": dict(session_row or {}).get("goal",""),
                                   "startedDateTime": session_started,
                                   "pageTimings": {"onLoad": -1}}],
                        "entries": entries}}
        with open(out_path, "w") as f:
            json.dump(har, f, indent=2, default=str)
        return BlockResult(success=True, data={"har_path": out_path, "entries": len(entries)})

    # ------------------------------------------------------------------
    # HTML Report
    # ------------------------------------------------------------------
    def _export_report(self, inputs: Dict[str, Any]) -> BlockResult:
        try:
            from jinja2 import Environment
            _env = Environment()
        except ImportError:
            return BlockResult(success=False, data={}, error="jinja2 not installed: pip install jinja2")
        sid = inputs.get("session_id", self._current_session)
        out_path = inputs.get("output_path", f"/tmp/{sid}_report.html")
        with self._conn() as c:
            session_row = dict(c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone() or {})
            actions = [dict(r) for r in c.execute("SELECT * FROM actions WHERE session_id=? ORDER BY timestamp", (sid,)).fetchall()]
            requests = [dict(r) for r in c.execute("SELECT * FROM requests WHERE session_id=? ORDER BY timestamp", (sid,)).fetchall()]
            screenshots = [dict(r) for r in c.execute("SELECT * FROM screenshots WHERE session_id=? ORDER BY timestamp", (sid,)).fetchall()]
            errors = [dict(r) for r in c.execute("SELECT * FROM errors WHERE session_id=?", (sid,)).fetchall()]
        started = session_row.get("started_at", "")
        finished = session_row.get("finished_at", self._now())
        try:
            from datetime import datetime as dt
            dur = int((dt.fromisoformat(finished.rstrip("Z")) - dt.fromisoformat(started.rstrip("Z"))).total_seconds())
        except Exception:
            dur = 0
        tmpl = _env.from_string(_REPORT_TEMPLATE)
        html = tmpl.render(
            session_id=sid, started_at=started, duration_s=dur,
            generated=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            total_requests=len(requests), total_actions=len(actions),
            total_screenshots=len(screenshots), error_count=len(errors),
            actions=actions, requests=requests, screenshots=screenshots, errors=errors,
        )
        with open(out_path, "w") as f:
            f.write(html)
        return BlockResult(success=True, data={"report_path": out_path})

    # ------------------------------------------------------------------
    # Attach to live Playwright browser
    # ------------------------------------------------------------------
    def _attach_to_browser(self, inputs: Dict[str, Any]) -> BlockResult:
        """Attach request/response/console/screenshot listeners to a BrowserControlBlock's page."""
        page = inputs.get("playwright_page")
        if page is None:
            browser_block = inputs.get("browser_block")
            if browser_block:
                page = browser_block.page
        if page is None:
            return BlockResult(success=False, data={}, error="Must pass playwright_page or BrowserControlBlock instance via browser_block")
        sid = inputs.get("session_id", self._current_session)
        t0 = {}
        def on_request(req):
            t0[req.url] = time.time()
            self._log_request({"session_id": sid, "method": req.method, "url": req.url,
                                "resource_type": req.resource_type, "request_headers": dict(req.headers),
                                "post_data": req.post_data or ""})
        def on_response(resp):
            dur = int((time.time() - t0.pop(resp.url, time.time())) * 1000)
            self._log_request({"session_id": sid, "method": "", "url": resp.url,
                                "status": resp.status, "response_headers": dict(resp.headers),
                                "duration_ms": dur})
        def on_console(msg):
            self._log_console({"session_id": sid, "level": msg.type, "message": msg.text})
        def on_pageerror(err):
            self._log_error({"session_id": sid, "message": str(err)})
        page.on("request", on_request)
        page.on("response", on_response)
        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        return BlockResult(success=True, data={"attached": True, "session_id": sid})

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="BrowserLoggerBlock",
            category="logging",
            description="SQLite session logger: log actions/requests/screenshots, export HAR + HTML report",
            input_ports=["action", "session_id", "playwright_page", "browser_block"],
            output_ports=["session_id", "report_path", "har_path"],
            config_schema={
                "db_path": {"type": "string", "default": "/tmp/browser_sessions.db"},
            },
            icon="📋",
            color="#10B981",
            port_types={"action": "text", "session_id": "text", "playwright_page": "any", "browser_block": "any", "report_path": "text", "har_path": "text"},
        )
