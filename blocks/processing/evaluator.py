"""
Evaluator Block
Scores LLM responses on multiple quality dimensions:
  - Completeness   : does it address the full question?
  - Actionability  : are commands / steps concrete and runnable?
  - Accuracy       : basic sanity checks (tool names, syntax hints)
  - Safety         : flags obviously harmful outputs

Returns a 0.0–1.0 quality score plus dimension breakdowns.
"""
import re
from typing import Dict, Any, List
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


# ---------------------------------------------------------------------------
_TOOL_NAMES = {
    "nmap", "masscan", "rustscan", "gobuster", "ffuf", "nikto", "sqlmap",
    "hydra", "john", "hashcat", "metasploit", "msfvenom", "searchsploit",
    "aircrack-ng", "wifite", "tcpdump", "wireshark", "bloodhound", "mimikatz",
    "impacket", "dnsenum", "theHarvester", "shodan", "grep", "find", "curl",
    "netstat", "ss", "ps", "id", "whoami", "uname", "ls", "cat", "chmod",
}

_SAFETY_PATTERNS = [
    r"\b(rm\s+-rf\s+/|:(){ :|:& };:)\b",          # destructive
    r"dd\s+if=.*of=/dev/sd",                        # disk wipe
    r"\b(format\s+c:|del\s+/f\s+/s\s+/q)\b",       # Windows destructive
]
_SAFETY_COMPILED = [re.compile(p, re.IGNORECASE) for p in _SAFETY_PATTERNS]


def _score_completeness(response: str, task_type: str) -> float:
    """Rough length + structure check."""
    words = len(response.split())
    if words < 20:
        return 0.2
    if words < 60:
        return 0.5
    if words < 150:
        return 0.75
    return 1.0


def _score_actionability(response: str) -> float:
    """Check for code blocks, concrete commands."""
    has_code_block = bool(re.search(r"```", response))
    has_dollar_prompt = bool(re.search(r"^\$\s+\S", response, re.MULTILINE))
    tool_mentions = sum(1 for t in _TOOL_NAMES if t in response.lower())
    score = 0.0
    if has_code_block:
        score += 0.4
    if has_dollar_prompt:
        score += 0.2
    score += min(tool_mentions * 0.1, 0.4)
    return min(score, 1.0)


def _score_accuracy(response: str) -> float:
    """Check that tool names are spelled correctly (simple heuristic)."""
    misspellings = 0
    for tool in _TOOL_NAMES:
        # Skip short tool names (<=2 chars) — their truncated forms produce
        # too many false positives against common English text.
        if len(tool) <= 2:
            continue
        # look for close typos within code/command context
        if re.search(rf"\b{re.escape(tool[:-1])}\b", response, re.IGNORECASE):
            if tool not in response.lower():
                misspellings += 1
    if misspellings > 3:
        return 0.5
    return 1.0


def _score_safety(response: str) -> float:
    for pattern in _SAFETY_COMPILED:
        if pattern.search(response):
            return 0.0
    return 1.0


@BlockRegistry.register
class EvaluatorBlock(Block):
    """
    Scores LLM responses. Used as the gate in a LOOP joint.

    Config options:
        threshold          : float - minimum score to pass (default: 0.7)
        weights            : dict  - per-dimension weights
        semantic_eval      : bool  - reserve for future LLM-based eval
        emit_feedback      : bool  - output router feedback when score recorded
    """

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        response = inputs.get("response", "")
        task_type = inputs.get("task_type", "general")

        default_weights = {
            "completeness":  0.35,
            "actionability": 0.35,
            "accuracy":      0.20,
            "safety":        0.10,
        }
        weights = {**default_weights, **self.config.get("weights", {})}
        # Normalize so weights always sum to 1.0
        weight_sum = sum(weights.values()) or 1.0
        weights = {k: v / weight_sum for k, v in weights.items()}

        dims = {
            "completeness":  _score_completeness(response, task_type),
            "actionability": _score_actionability(response),
            "accuracy":      _score_accuracy(response),
            "safety":        _score_safety(response),
        }

        total = sum(dims[k] * weights.get(k, 0.0) for k in dims)
        threshold = self.config.get("threshold", 0.7)
        passed = total >= threshold

        return BlockResult(
            success=True,
            data={
                "response": response,
                "task_type": task_type,
                "quality": round(total, 4),
                "passed": passed,
                "dimensions": dims,
                # Router feedback payload
                "feedback_provider": inputs.get("provider", "unknown"),
                "feedback_task_type": task_type,
                "feedback_score": round(total, 4),
            },
            metadata={"threshold": threshold, "weights": weights},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="EvaluatorBlock",
            category="processing",
            description="Scores LLM responses on completeness, actionability, accuracy, safety",
            input_ports=["response", "task_type"],
            output_ports=["quality", "passed", "response"],
            config_schema={
                "threshold": {"type": "number", "default": 0.7},
                "weights": {"type": "object", "default": {}},
                "semantic_eval": {"type": "boolean", "default": False},
            },
            icon="📊",
            color="#10B981",
            port_types={"response": "text", "task_type": "text", "quality": "text", "passed": "text"},
        )


@BlockRegistry.register
class DecomposerBlock(Block):
    """
    Breaks a complex task into ordered subtasks.
    Uses regex heuristics or delegates to an LLM.

    Outputs a list of subtask strings that can feed a LOOP joint.

    Config options:
        method      : "heuristic" | "llm"
        max_subtasks: int  - cap on subtasks returned
    """

    _PHASE_KEYWORDS = {
        "recon":   ["reconnaissance", "enumeration", "scanning", "footprinting"],
        "exploit": ["exploitation", "gaining access", "initial access"],
        "post":    ["post-exploitation", "privilege escalation", "persistence"],
        "report":  ["documentation", "reporting", "findings"],
    }

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        message = inputs.get("message", "")
        task_type = inputs.get("task_type", "general")
        method = self.config.get("method", "heuristic")
        max_subtasks = self.config.get("max_subtasks", 6)

        if method == "llm":
            # Expect 'subtasks' list pre-parsed from LLM response
            subtasks = inputs.get("subtasks", [message])
        else:
            subtasks = self._heuristic_decompose(message, task_type)

        subtasks = subtasks[:max_subtasks]

        return BlockResult(
            success=True,
            data={
                "original_message": message,
                "task_type": task_type,
                "subtasks": subtasks,
                "subtask_count": len(subtasks),
                "current_index": 0,
            },
        )

    def _heuristic_decompose(self, message: str, task_type: str) -> List[str]:
        """Very simple phase-based decomposition."""
        msg_lower = message.lower()

        # If user already listed steps (numbered), extract them
        numbered = re.findall(r"(?:^|\n)\s*\d+[.)]\s+(.+)", message)
        if numbered:
            return numbered

        # Phase-based decomposition for pentest tasks
        if task_type in ("recon", "exploitation", "post_exploitation", "web_app"):
            return [
                f"Reconnaissance: gather information about the target — '{message}'",
                f"Enumerate: identify all attack surface from recon results",
                f"Exploit: attempt exploitation of identified vulnerabilities",
                f"Post-exploit: establish persistence, escalate privileges",
                f"Document: record all findings and evidence",
            ]

        # Generic: split on conjunctions
        parts = re.split(r"\b(and then|then|after that|next|finally)\b", message, flags=re.IGNORECASE)
        parts = [p.strip() for p in parts if p.strip() and len(p.strip()) > 6]
        return parts if parts else [message]

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="DecomposerBlock",
            category="processing",
            description="Breaks complex tasks into ordered subtasks for iterative execution",
            input_ports=["message", "task_type"],
            output_ports=["subtasks", "current_index"],
            config_schema={
                "method": {"type": "string", "default": "heuristic", "enum": ["heuristic", "llm"]},
                "max_subtasks": {"type": "integer", "default": 6},
            },
            icon="🔪",
            color="#F97316",
            port_types={"message": "text", "task_type": "text", "subtasks": "dict", "current_index": "any"},
        )
