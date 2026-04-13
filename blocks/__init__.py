"""
blocks/__init__.py — central export for all block classes.
Import everything from here for clean consumer code:

    from blocks import RAGBlock, BrowserControlBlock, VisionAnalysisBlock, ...
"""

# ── Core ──────────────────────────────────────────────────────────────────
from blocks.base import (
    Block,
    BlockResult,
    BlockMetadata,
    BlockRegistry,
    JointType,
    Joint,
)

# ── LLM Providers ─────────────────────────────────────────────────────────
from blocks.llm_providers import (
    OpenAIProviderBlock,
    AnthropicProviderBlock,
    LiteLLMProviderBlock,
    OllamaProviderBlock,
    XAIGrokProviderBlock,
    OpenRouterProviderBlock,
    CopilotCLIProviderBlock,
    GroqProviderBlock,
)

# ── Memory ────────────────────────────────────────────────────────────────
from blocks.memory import (
    ChromaMemoryBlock,
    SQLiteMemoryBlock,
    RedisMemoryBlock,
    InMemoryBlock,
)

# ── Personalities ─────────────────────────────────────────────────────────
from blocks.personalities import (
    RedTeamAggressivePersonality,
    StealthyPersonality,
    EducationalPersonality,
    BlueTeamDefensivePersonality,
    ThoroughAnalystPersonality,
    CTFSpeedrunPersonality,
    NimiAgentPersonality,
    NimiAskPersonality,
    NimiPlanPersonality,
)

# ── Input ─────────────────────────────────────────────────────────────────
from blocks.input.cli_input import CLIInputBlock
from blocks.input.web_input import WebInputBlock

# ── Processing ────────────────────────────────────────────────────────────
from blocks.processing.classifier import TaskClassifierBlock
from blocks.processing.router import SmartRouterBlock
from blocks.processing.evaluator import EvaluatorBlock, DecomposerBlock

# ── Actions ───────────────────────────────────────────────────────────────
from blocks.actions.tool_exec import ToolExecutorBlock
from blocks.actions.shell_exec import ShellExecBlock

# ── Retrieval ─────────────────────────────────────────────────────────────
from blocks.retrieval import (
    RAGBlock,
    KAGBlock,
    FlowRAGBlock,
    HybridSearchBlock,
)

# ── Browser ───────────────────────────────────────────────────────────────
from blocks.browser import (
    BrowserControlBlock,
    BrowserLoginBlock,
    BrowserStealthBlock,
)

# ── Vision ────────────────────────────────────────────────────────────────
from blocks.vision import (
    ScreenCaptureBlock,
    VisionAnalysisBlock,
    VisualAgentBlock,
)

# ── GitHub ────────────────────────────────────────────────────────────────
from blocks.github_tools import (
    GitHubToolBlock,
    TopReposBlock,
)

# ── Logging / Session ─────────────────────────────────────────────────────
from blocks.logging_browser import BrowserLoggerBlock

# ── Operator interfaces ───────────────────────────────────────────────────
from blocks.operator import ChatWebUIBlock, CLIOperatorBlock

# ── Convenience: list of all available block classes ─────────────────────
ALL_BLOCKS = [
    # LLM
    OpenAIProviderBlock, AnthropicProviderBlock, LiteLLMProviderBlock, OllamaProviderBlock,
    XAIGrokProviderBlock, OpenRouterProviderBlock, CopilotCLIProviderBlock, GroqProviderBlock,
    # Memory
    ChromaMemoryBlock, SQLiteMemoryBlock, RedisMemoryBlock, InMemoryBlock,
    # Personalities
    RedTeamAggressivePersonality, StealthyPersonality, EducationalPersonality,
    BlueTeamDefensivePersonality, ThoroughAnalystPersonality, CTFSpeedrunPersonality,
    NimiAgentPersonality, NimiAskPersonality, NimiPlanPersonality,
    # Input
    CLIInputBlock, WebInputBlock,
    # Processing
    TaskClassifierBlock, SmartRouterBlock, EvaluatorBlock, DecomposerBlock,
    # Actions
    ToolExecutorBlock, ShellExecBlock,
    # Retrieval
    RAGBlock, KAGBlock, FlowRAGBlock, HybridSearchBlock,
    # Browser
    BrowserControlBlock, BrowserLoginBlock, BrowserStealthBlock,
    # Vision
    ScreenCaptureBlock, VisionAnalysisBlock, VisualAgentBlock,
    # GitHub
    GitHubToolBlock, TopReposBlock,
    # Logging
    BrowserLoggerBlock,
    # Operator
    ChatWebUIBlock, CLIOperatorBlock,
]

__all__ = [cls.__name__ for cls in ALL_BLOCKS] + [
    "Block", "BlockResult", "BlockMetadata", "BlockRegistry", "JointType", "Joint",
    "ALL_BLOCKS",
]
