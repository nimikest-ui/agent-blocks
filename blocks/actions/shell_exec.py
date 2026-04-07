"""
Shell Executor Block
Executes arbitrary shell commands (more permissive than ToolExecutorBlock).
Intended for scripting, file operations, and pipeline commands rather than
single-tool invocations.

Use ToolExecutorBlock for structured tool calls — use this block when you
need raw shell power (pipes, redirects, loops, etc.).
"""
import subprocess
import os
from typing import Dict, Any
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


@BlockRegistry.register
class ShellExecBlock(Block):
    """
    Runs arbitrary shell commands.

    Config options:
        shell           : str  - shell to use (default: "/bin/zsh")
        timeout         : int  - seconds (default: 60)
        working_dir     : str  - cwd (defaults to $HOME)
        env_extra       : dict - extra environment variables
        max_output_bytes: int  - truncate output (default: 131072 = 128 KB)
        capture_stderr  : bool - merge stderr into stdout (default: False)
        dry_run         : bool - print but do not run (default: False)
    """

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        command = inputs.get("command", "")
        if not command:
            return BlockResult(success=False, data={}, error="No command provided")

        if self.config.get("dry_run", False):
            return BlockResult(success=True, data={"command": command, "dry_run": True})

        shell = self.config.get("shell", "/bin/zsh")
        timeout = self.config.get("timeout", 60)
        cwd = self.config.get("working_dir", os.path.expanduser("~"))
        max_bytes = self.config.get("max_output_bytes", 131072)
        capture_stderr = self.config.get("capture_stderr", False)

        env = os.environ.copy()
        env.update(self.config.get("env_extra", {}))

        stderr_dest = subprocess.STDOUT if capture_stderr else subprocess.PIPE

        try:
            proc = subprocess.run(
                [shell, "-c", command],
                stdout=subprocess.PIPE,
                stderr=stderr_dest,
                timeout=timeout,
                cwd=cwd,
                env=env,
            )
            stdout = proc.stdout.decode(errors="replace")[:max_bytes]
            stderr = "" if capture_stderr else proc.stderr.decode(errors="replace")[:max_bytes // 4]

            return BlockResult(
                success=proc.returncode == 0,
                data={
                    "command": command,
                    "stdout": stdout,
                    "stderr": stderr,
                    "returncode": proc.returncode,
                    "cwd": cwd,
                },
                metadata={"output_bytes": len(stdout)},
            )
        except subprocess.TimeoutExpired:
            return BlockResult(success=False, data={"command": command}, error=f"Timed out after {timeout}s")
        except Exception as e:
            return BlockResult(success=False, data={"command": command}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="ShellExecBlock",
            category="action",
            description="Run arbitrary shell commands (pipes, redirects, loops)",
            input_ports=["command"],
            output_ports=["stdout", "stderr", "returncode"],
            config_schema={
                "shell": {"type": "string", "default": "/bin/zsh"},
                "timeout": {"type": "integer", "default": 60},
                "working_dir": {"type": "string", "required": False},
                "env_extra": {"type": "object", "default": {}},
                "max_output_bytes": {"type": "integer", "default": 131072},
                "capture_stderr": {"type": "boolean", "default": False},
                "dry_run": {"type": "boolean", "default": False},
            },
            icon="💻",
            color="#64748B",
            port_types={"command": "command", "stdout": "text", "stderr": "text", "returncode": "any"},
        )
