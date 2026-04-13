"""
Tool Executor Block
Executes Kali Linux / standard Linux tools based on LLM-generated commands.

Safety model:
  - Commands are validated against a whitelist of known tool names
  - A `confirmation_required` mode asks user before running
  - Dry-run mode returns what would be executed without running
  - Output is capped at `max_output_bytes` to prevent OOM
"""
import re
import subprocess
import shlex
from typing import Dict, Any, List, Optional
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


# ---------------------------------------------------------------------------
_ALLOWED_TOOLS = {
    # Recon
    "nmap", "masscan", "rustscan", "dnsenum", "whois", "theHarvester",
    "shodan", "amass", "sublist3r", "dnsrecon", "fierce", "recon-ng",
    # Web
    "gobuster", "ffuf", "nikto", "sqlmap", "wfuzz", "dirb", "whatweb",
    "wpscan", "curl", "wget", "httpie",
    # Exploitation
    "metasploit", "msfconsole", "msfvenom", "searchsploit", "hydra",
    "medusa", "ncrack", "john", "hashcat",
    # Post-exploitation
    "impacket-psexec", "impacket-secretsdump", "impacket-wmiexec",
    "crackmapexec", "evil-winrm", "smbclient",
    # Wireless
    "aircrack-ng", "airmon-ng", "airodump-ng", "aireplay-ng", "wifite",
    # Linux utilities
    "ncat", "nc", "netcat", "tcpdump", "tshark", "wireshark",
    "grep", "awk", "sed", "find", "locate", "which", "file",
    "strings", "exiftool", "binwalk", "foremost", "volatility",
    "netstat", "ss", "ps", "lsof", "id", "whoami", "uname", "hostname",
    "ip", "ifconfig", "route", "traceroute", "ping", "ssh", "scp",
    "openssl", "gpg", "base64", "xxd", "hexdump", "python3", "python",
    "perl", "ruby", "bash", "sh", "zsh",
}

_DANGEROUS_PATTERNS = [
    r"rm\s+-rf\s+/",
    r"dd\s+if=.*of=/dev/(sd|nvme|hd)",
    r"mkfs",
    r":(){ :|:& };:",
    r">\s*/dev/(sd|nvme|hd)",
    r"shred\s+.*/(dev|boot|etc|usr|bin|sbin)",
]
_DANGEROUS_RE = [re.compile(p, re.IGNORECASE) for p in _DANGEROUS_PATTERNS]


# Positional arg keys — these are passed as bare values, not --key value
_POSITIONAL_ARGS = {"target", "host", "url", "ip", "file", "path", "domain", "address"}


def _json_tool_call_to_cmd(text: str) -> Optional[str]:
    """Convert JSON tool call {"tool": "...", "args": {...}} to a shell command string."""
    import json
    stripped = text.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return None
    try:
        obj = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return None
    tool = obj.get("tool", "").strip()
    if not tool:
        return None
    args = obj.get("args", {})
    parts = [tool]
    positional = []
    flags = []
    for k, v in args.items():
        sv = str(v) if v is not None else ""
        if k in _POSITIONAL_ARGS:
            positional.append(sv)
        elif isinstance(v, bool):
            if v:
                flags.append(f"--{k.replace('_', '-')}")
        elif sv.startswith("-"):
            # Already a flag value like "-sV" or "--script=vuln" — pass as-is
            flags.append(sv)
        elif sv:
            flags.append(f"--{k.replace('_', '-')} {sv}")
    parts.extend(flags)
    parts.extend(positional)
    return " ".join(parts)


def _extract_command(text: str) -> Optional[str]:
    """Extract first command from LLM response (code block, JSON tool call, or bare command)."""
    # Prefer fenced code block
    code_match = re.search(r"```(?:bash|sh|zsh)?\s*\n?(.*?)```", text, re.DOTALL)
    if code_match:
        lines = [l.strip() for l in code_match.group(1).strip().splitlines()
                 if l.strip() and not l.strip().startswith("#")]
        if lines:
            return lines[0]

    # JSON tool call format: {"tool": "nmap", "args": {"target": "127.0.0.1"}}
    json_cmd = _json_tool_call_to_cmd(text)
    if json_cmd:
        return json_cmd

    # Dollar-prompt line
    dollar = re.search(r"^\$?\s*([\w/].*)", text, re.MULTILINE)
    if dollar:
        return dollar.group(1).strip()

    return text.strip().splitlines()[0].strip() if text.strip() else None


def _is_command_safe(cmd: str) -> tuple:
    """Returns (is_safe: bool, reason: str)."""
    for pat in _DANGEROUS_RE:
        if pat.search(cmd):
            return False, f"Matched dangerous pattern: {pat.pattern}"
    return True, "ok"


def _is_tool_allowed(cmd: str, whitelist: set) -> tuple:
    """Returns (allowed: bool, tool_name: str)."""
    try:
        parts = shlex.split(cmd)
    except ValueError:
        parts = cmd.split()
    if not parts:
        return False, ""
    tool = parts[0].lstrip("./")
    # Handle paths like /usr/bin/nmap → nmap
    tool = tool.split("/")[-1]
    return (tool in whitelist), tool


@BlockRegistry.register
class ToolExecutorBlock(Block):
    """
    Runs shell commands extracted from LLM responses.

    Config options:
        confirmation_required : bool  - ask user before executing (default: False)
        dry_run               : bool  - log but do not execute (default: False)
        allowed_tools         : list  - extend or override whitelist
        timeout               : int   - command timeout in seconds (default: 120)
        max_output_bytes      : int   - truncate output at this size (default: 65536)
        working_dir           : str   - cwd for commands
        shell                 : bool  - run via shell=True (less safe, default: False)
    """

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        response = inputs.get("response", "")
        # Allow direct command override
        raw_cmd = inputs.get("command") or _extract_command(response)

        if not raw_cmd:
            return BlockResult(success=False, data={}, error="No command found in response")

        # Build effective whitelist
        extra = self.config.get("allowed_tools", [])
        whitelist = _ALLOWED_TOOLS | set(extra)

        # Safety checks
        safe, reason = _is_command_safe(raw_cmd)
        if not safe:
            return BlockResult(success=False, data={"command": raw_cmd}, error=f"Safety block: {reason}")

        allowed, tool_name = _is_tool_allowed(raw_cmd, whitelist)
        if not allowed:
            return BlockResult(
                success=False,
                data={"command": raw_cmd, "tool": tool_name},
                error=f"Tool '{tool_name}' not in allowed list",
            )

        # Dry run
        if self.config.get("dry_run", False):
            return BlockResult(
                success=True,
                data={"command": raw_cmd, "tool": tool_name, "dry_run": True, "stdout": "", "stderr": ""},
            )

        # Confirmation
        if self.config.get("confirmation_required", False):
            try:
                confirm = input(f"\n[ToolExec] Run command?\n  {raw_cmd}\n  [y/N] ").strip().lower()
            except EOFError:
                confirm = "n"
            if confirm != "y":
                return BlockResult(success=False, data={"command": raw_cmd}, error="User declined execution")

        # Execute
        timeout = self.config.get("timeout", 120)
        max_bytes = self.config.get("max_output_bytes", 65536)
        cwd = self.config.get("working_dir", None)
        use_shell = self.config.get("shell", False)

        try:
            args = raw_cmd if use_shell else shlex.split(raw_cmd)
            result = subprocess.run(
                args,
                capture_output=True,
                timeout=timeout,
                cwd=cwd,
                shell=use_shell,
            )
            stdout = result.stdout.decode(errors="replace")[:max_bytes]
            stderr = result.stderr.decode(errors="replace")[:max_bytes // 4]
            return BlockResult(
                success=result.returncode == 0,
                data={
                    "command": raw_cmd,
                    "tool": tool_name,
                    "stdout": stdout,
                    "stderr": stderr,
                    "returncode": result.returncode,
                },
                metadata={"output_len": len(stdout)},
            )
        except subprocess.TimeoutExpired:
            return BlockResult(success=False, data={"command": raw_cmd}, error=f"Command timed out after {timeout}s")
        except Exception as e:
            return BlockResult(success=False, data={"command": raw_cmd}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="ToolExecutorBlock",
            category="action",
            description="Executes Kali/Linux tools from LLM-generated commands with safety checks",
            input_ports=["response", "command"],
            output_ports=["stdout", "stderr", "returncode"],
            config_schema={
                "confirmation_required": {"type": "boolean", "default": False},
                "dry_run": {"type": "boolean", "default": False},
                "allowed_tools": {"type": "array", "default": []},
                "timeout": {"type": "integer", "default": 120},
                "max_output_bytes": {"type": "integer", "default": 65536},
                "working_dir": {"type": "string", "required": False},
                "shell": {"type": "boolean", "default": False},
            },
            icon="⚙️",
            color="#EF4444",
            port_types={"response": "text", "command": "command", "stdout": "text", "stderr": "text", "returncode": "any"},
        )
