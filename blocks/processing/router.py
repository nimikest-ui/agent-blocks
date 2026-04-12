"""
Smart Router Block
Selects which LLM provider block to forward the message to, based on:
  - Task type (from ClassifierBlock)
  - Personality preference
  - Provider availability / cost / latency history
  - Learning (tracks success rates per provider-task_type pair)
"""
import json
import os
from typing import Dict, Any, Optional
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


# Default routing table: task_type → preferred provider block_id hint
_DEFAULT_ROUTING: Dict[str, str] = {
    "recon":              "grok",
    "web_app":            "grok",
    "exploitation":       "grok",
    "post_exploitation":  "grok",
    "wireless":           "grok",
    "crypto":             "claude",
    "forensics":          "grok",
    "code":               "copilot",
    "report":             "claude",
    "general":            "grok",
}


@BlockRegistry.register
class SmartRouterBlock(Block):
    """
    Routes the message + task_type to the best available LLM provider.

    Config options:
        routing_table    : dict  - task_type → provider key overrides
        providers        : list  - ordered list of provider keys to try
        learning_enabled : bool  - update scores from EvalBlock feedback
        stats_file       : str   - path to persist provider stats JSON
        min_samples      : int   - min evals before trusting learned scores
    """

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._stats: Dict[str, Dict[str, float]] = {}  # provider → task_type → avg_score
        self._counts: Dict[str, Dict[str, int]] = {}
        self._load_stats()

    def _stats_path(self) -> Optional[str]:
        return self.config.get("stats_file")

    def _load_stats(self):
        path = self._stats_path()
        if path and os.path.exists(path):
            try:
                with open(path) as f:
                    data = json.load(f)
                self._stats = data.get("stats", {})
                self._counts = data.get("counts", {})
            except Exception:
                pass

    def _save_stats(self):
        path = self._stats_path()
        if path:
            try:
                with open(path, "w") as f:
                    json.dump({"stats": self._stats, "counts": self._counts}, f, indent=2)
            except Exception:
                pass

    def _choose_provider(self, task_type: str) -> str:
        routing = {**_DEFAULT_ROUTING, **self.config.get("routing_table", {})}
        default = routing.get(task_type, "grok")

        if not self.config.get("learning_enabled", True):
            return default

        min_samples = self.config.get("min_samples", 3)
        providers = self.config.get("providers", list(dict.fromkeys(_DEFAULT_ROUTING.values())))

        # Pick provider with highest average score for this task_type (if enough data)
        best_provider = default
        best_score = -1.0
        for provider in providers:
            count = self._counts.get(provider, {}).get(task_type, 0)
            if count >= min_samples:
                score = self._stats.get(provider, {}).get(task_type, 0.0)
                if score > best_score:
                    best_score = score
                    best_provider = provider

        return best_provider

    def _record_feedback(self, provider: str, task_type: str, score: float):
        """Update running average score for provider+task_type."""
        if provider not in self._stats:
            self._stats[provider] = {}
            self._counts[provider] = {}
        prev_count = self._counts[provider].get(task_type, 0)
        prev_avg = self._stats[provider].get(task_type, 0.0)
        new_count = prev_count + 1
        new_avg = (prev_avg * prev_count + score) / new_count
        self._stats[provider][task_type] = new_avg
        self._counts[provider][task_type] = new_count
        self._save_stats()

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        # Feedback mode: EvalBlock posts score back
        if "feedback_provider" in inputs:
            self._record_feedback(
                provider=inputs["feedback_provider"],
                task_type=inputs.get("feedback_task_type", "general"),
                score=inputs.get("feedback_score", 0.5),
            )
            return BlockResult(success=True, data={"feedback_recorded": True})

        message = inputs.get("message", "")
        task_type = inputs.get("task_type", "general")
        system_prompt = inputs.get("system_prompt", "")
        behavior = inputs.get("behavior", {})

        chosen = self._choose_provider(task_type)

        return BlockResult(
            success=True,
            data={
                "message": message,
                "task_type": task_type,
                "chosen_provider": chosen,
                "system_prompt": system_prompt,
                "behavior": behavior,
                "messages": [{"role": "user", "content": message}],
            },
            metadata={"router_stats": self._stats.get(chosen, {})},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="SmartRouterBlock",
            category="processing",
            description="Routes task to best LLM provider based on task type and learned performance",
            input_ports=["message", "task_type", "system_prompt", "behavior"],
            output_ports=["message", "chosen_provider", "messages"],
            config_schema={
                "routing_table": {"type": "object", "default": {}},
                "providers": {"type": "array", "default": ["grok", "claude", "ollama"]},
                "learning_enabled": {"type": "boolean", "default": True},
                "stats_file": {"type": "string", "required": False},
                "min_samples": {"type": "integer", "default": 3},
            },
            icon="🔀",
            color="#8B5CF6",
            port_types={"message": "text", "task_type": "text", "system_prompt": "text", "behavior": "text", "chosen_provider": "text", "messages": "messages"},
        )
