"""
CLI Input Block - Reads user input from command line / stdin.
Supports interactive mode, piped input, and file input.
"""
import sys
import os
from typing import Dict, Any
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


@BlockRegistry.register
class CLIInputBlock(Block):
    """
    Input block for command-line interface.
    Reads from stdin, file, or a pre-set message.
    
    Config options:
        prompt       : str  - Prompt string shown to user (default: ">> ")
        multiline    : bool - Allow multi-line input until EOF marker
        eof_marker   : str  - Marker that ends multiline input (default: "END")
        input_file   : str  - If set, read from this file path
        static_input : str  - If set, return this fixed string (useful for testing)
    """

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        static = self.config.get("static_input") or inputs.get("static_input")
        if static:
            return self._wrap(static)

        input_file = self.config.get("input_file")
        if input_file:
            try:
                with open(input_file, "r") as f:
                    text = f.read().strip()
                return self._wrap(text, source="file", path=input_file)
            except Exception as e:
                return BlockResult(success=False, data={}, error=str(e))

        multiline = self.config.get("multiline", False)
        eof_marker = self.config.get("eof_marker", "END")
        prompt = self.config.get("prompt", ">> ")

        try:
            if not sys.stdin.isatty():
                # Piped input
                text = sys.stdin.read().strip()
                return self._wrap(text, source="pipe")

            if multiline:
                print(f"(Multi-line input — type '{eof_marker}' on its own line to finish)")
                lines = []
                while True:
                    line = input(prompt)
                    if line.strip() == eof_marker:
                        break
                    lines.append(line)
                text = "\n".join(lines).strip()
            else:
                text = input(prompt).strip()

            return self._wrap(text, source="cli")

        except (EOFError, KeyboardInterrupt):
            return BlockResult(success=False, data={}, error="Input interrupted")

    def _wrap(self, text: str, source: str = "static", **extra) -> BlockResult:
        return BlockResult(
            success=True,
            data={
                "message": text,
                "raw": text,
                "source": source,
                **extra,
            },
            metadata={"char_count": len(text), "word_count": len(text.split())},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="CLIInputBlock",
            category="input",
            description="Command-line / stdin input block",
            input_ports=[],
            output_ports=["message"],
            config_schema={
                "prompt": {"type": "string", "default": ">> "},
                "multiline": {"type": "boolean", "default": False},
                "eof_marker": {"type": "string", "default": "END"},
                "input_file": {"type": "string", "required": False},
                "static_input": {"type": "string", "required": False},
            },
            icon="⌨️",
            color="#1E293B",
            port_types={"message": "text"},
        )
