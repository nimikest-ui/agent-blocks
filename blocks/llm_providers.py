"""
LLM Provider Blocks - Multiple implementations using different libraries.
Each provides the same interface but uses different backends.
"""
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry
from typing import Dict, Any, Generator, List
import os
import shutil
import subprocess


# ============================================================================
# VARIANT 1: OpenAI SDK (for Grok, OpenRouter, OpenAI-compatible APIs)
# ============================================================================

@BlockRegistry.register
class OpenAIProviderBlock(Block):
    """LLM provider using OpenAI SDK (works with Grok, OpenRouter, etc.)"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None
    
    def _init_client(self):
        if self.client is None:
            try:
                from openai import OpenAI
                self.client = OpenAI(
                    api_key=self.config.get("api_key", os.getenv("OPENAI_API_KEY")),
                    base_url=self.config.get("base_url", "https://api.openai.com/v1")
                )
            except ImportError:
                raise ImportError("openai package not installed: pip install openai")
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()
        
        messages = inputs.get("messages", [])
        model = self.config.get("model", "gpt-4")
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)
        stream = inputs.get("stream", False)
        
        try:
            if stream:
                response_text = self._stream_completion(messages, model, temperature, max_tokens)
            else:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                response_text = response.choices[0].message.content
            
            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "openai_sdk"
                },
                metadata={
                    "tokens_used": getattr(response, 'usage', {}).get('total_tokens', 0) if not stream else None
                }
            )
        
        except Exception as e:
            return BlockResult(
                success=False,
                data={},
                error=str(e)
            )
    
    def _stream_completion(self, messages, model, temperature, max_tokens):
        """Handle streaming responses"""
        full_response = ""
        stream = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        for chunk in stream:
            if chunk.choices[0].delta.content:
                full_response += chunk.choices[0].delta.content
        
        return full_response
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="OpenAIProviderBlock",
            category="processing",
            description="LLM provider using OpenAI SDK (Grok, OpenRouter, OpenAI)",
            input_ports=["messages", "stream"],
            output_ports=["response"],
            config_schema={
                "api_key": {"type": "string", "required": True},
                "base_url": {"type": "string", "default": "https://api.openai.com/v1"},
                "model": {"type": "string", "default": "gpt-4"},
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000}
            },
            icon="🤖",
            color="#10A37F",
            port_types={"messages": "messages", "stream": "any", "response": "text"},
        )


# ============================================================================
# VARIANT 2: Anthropic SDK (for Claude)
# ============================================================================

@BlockRegistry.register
class AnthropicProviderBlock(Block):
    """LLM provider using Anthropic SDK for Claude"""
    
    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None
    
    def _init_client(self):
        if self.client is None:
            try:
                from anthropic import Anthropic
                self.client = Anthropic(
                    api_key=self.config.get("api_key", os.getenv("ANTHROPIC_API_KEY"))
                )
            except ImportError:
                raise ImportError("anthropic package not installed: pip install anthropic")
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()
        
        messages = inputs.get("messages", [])
        model = self.config.get("model", "claude-sonnet-4-20250514")
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)
        system_prompt = inputs.get("system_prompt", "")
        
        try:
            # Anthropic uses system parameter separately
            response = self.client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=messages
            )
            
            response_text = response.content[0].text
            
            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "anthropic"
                },
                metadata={
                    "tokens_used": response.usage.total_tokens
                }
            )
        
        except Exception as e:
            return BlockResult(
                success=False,
                data={},
                error=str(e)
            )
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="AnthropicProviderBlock",
            category="processing",
            description="LLM provider using Anthropic SDK for Claude",
            input_ports=["messages", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "api_key": {"type": "string", "required": True},
                "model": {"type": "string", "default": "claude-sonnet-4-20250514"},
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000}
            },
            icon="🧠",
            color="#191919",
            port_types={"messages": "messages", "system_prompt": "text", "response": "text"},
        )


# ============================================================================
# VARIANT 3: LiteLLM (Universal router for 100+ LLM providers)
# ============================================================================

@BlockRegistry.register
class LiteLLMProviderBlock(Block):
    """Universal LLM provider using LiteLLM - supports 100+ providers"""
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        try:
            from litellm import completion
        except ImportError:
            return BlockResult(
                success=False,
                data={},
                error="litellm not installed: pip install litellm"
            )
        
        messages = inputs.get("messages", [])
        model = self.config.get("model", "gpt-3.5-turbo")
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)
        
        # LiteLLM can auto-route based on model string
        # Format: provider/model (e.g., "anthropic/claude-2", "together_ai/meta-llama")
        try:
            response = completion(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                api_key=self.config.get("api_key")
            )
            
            response_text = response.choices[0].message.content
            
            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "litellm"
                },
                metadata={
                    "tokens_used": response.usage.total_tokens
                }
            )
        
        except Exception as e:
            return BlockResult(
                success=False,
                data={},
                error=str(e)
            )
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="LiteLLMProviderBlock",
            category="processing",
            description="Universal LLM router supporting 100+ providers via LiteLLM",
            input_ports=["messages"],
            output_ports=["response"],
            config_schema={
                "model": {"type": "string", "required": True, 
                         "examples": ["gpt-4", "anthropic/claude-2", "ollama/llama3"]},
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000},
                "api_key": {"type": "string", "required": False}
            },
            icon="🌐",
            color="#FF6B6B",
            port_types={"messages": "messages", "response": "text"},
        )


# ============================================================================
# VARIANT 4: Ollama (Local inference — dynamic model list)
# ============================================================================

@BlockRegistry.register
class OllamaProviderBlock(Block):
    """Local LLM inference using Ollama — picks from your downloaded models."""

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        import requests

        base_url = self.config.get("base_url", "http://localhost:11434")
        model = self.config.get("model", "llama3")
        messages = inputs.get("messages", [])
        system_prompt = inputs.get("system_prompt", "")
        temperature = self.config.get("temperature", 0.7)

        # If plain string prompt instead of messages list, wrap it
        if not messages:
            msg_text = inputs.get("message", "")
            if msg_text:
                messages = [{"role": "user", "content": msg_text}]
        if system_prompt and messages:
            messages = [{"role": "system", "content": system_prompt}] + messages

        try:
            response = requests.post(
                f"{base_url}/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "options": {"temperature": temperature},
                    "stream": False,
                },
                timeout=120,
            )
            response.raise_for_status()
            result = response.json()
            response_text = result["message"]["content"]

            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "ollama",
                },
                metadata={
                    "eval_count": result.get("eval_count"),
                    "total_duration": result.get("total_duration"),
                },
            )
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="OllamaProviderBlock",
            category="llm",
            description="Local LLM via Ollama — uses your downloaded models",
            input_ports=["messages", "message", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "base_url": {"type": "string", "default": "http://localhost:11434"},
                "model": {
                    "type": "string",
                    "default": "llama3",
                    "dynamic_source": "ollama",
                    "description": "Pick from your downloaded Ollama models",
                },
                "temperature": {"type": "number", "default": 0.7},
            },
            icon="🦙",
            color="#8B5CF6",
            port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"},
        )


# ============================================================================
# VARIANT 5: xAI Grok (OpenAI-compatible)
# ============================================================================

XAI_MODELS = [
    ("grok-4-1-fast-non-reasoning", "$0.20 / $0.50"),
    ("grok-4-1-fast-reasoning", "$0.20 / $0.50"),
    ("grok-4.20-0309-non-reasoning", "$2.00 / $6.00"),
    ("grok-4.20-0309-reasoning", "$2.00 / $6.00"),
    ("grok-4.20-multi-agent-0309", "$2.00 / $6.00"),
]


@BlockRegistry.register
class XAIGrokProviderBlock(Block):
    """xAI Grok models — fast & powerful reasoning LLMs."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None

    def _init_client(self):
        if self.client is None:
            try:
                from openai import OpenAI
                self.client = OpenAI(
                    api_key=self.config.get("api_key", os.getenv("XAI_API_KEY", "")),
                    base_url="https://api.x.ai/v1",
                )
            except ImportError:
                raise ImportError("openai package required: pip install openai")

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()

        messages = inputs.get("messages", [])
        system_prompt = inputs.get("system_prompt", "")
        if not messages:
            msg_text = inputs.get("message", "")
            if msg_text:
                messages = [{"role": "user", "content": msg_text}]
        if system_prompt and messages:
            messages = [{"role": "system", "content": system_prompt}] + messages

        # Extract the actual model name (strip pricing suffix for display-only models)
        raw_model = self.config.get("model", "grok-4-1-fast-non-reasoning")
        model = raw_model.split(" ")[0] if " " in raw_model else raw_model
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            response_text = response.choices[0].message.content

            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "xai_grok",
                },
                metadata={
                    "tokens_used": getattr(response.usage, "total_tokens", None)
                    if response.usage
                    else None,
                },
            )
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        model_enum = [f"{name}  ({price})" for name, price in XAI_MODELS]
        return BlockMetadata(
            name="XAIGrokProviderBlock",
            category="llm",
            description="xAI Grok — fast reasoning models via x.ai API",
            input_ports=["messages", "message", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "api_key": {
                    "type": "string",
                    "description": "xAI API key (or env XAI_API_KEY)",
                },
                "model": {
                    "type": "string",
                    "default": model_enum[0],
                    "enum": model_enum,
                    "description": "Grok model — prices shown as input / output per 1M tokens",
                },
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000},
            },
            icon="⚡",
            color="#1DA1F2",
            port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"},
        )


# ============================================================================
# VARIANT 6: OpenRouter (free & paid models, OpenAI-compatible)
# ============================================================================

@BlockRegistry.register
class OpenRouterProviderBlock(Block):
    """OpenRouter.ai — access hundreds of models, including free ones."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None

    def _init_client(self):
        if self.client is None:
            try:
                from openai import OpenAI
                self.client = OpenAI(
                    api_key=self.config.get(
                        "api_key", os.getenv("OPENROUTER_API_KEY", "")
                    ),
                    base_url="https://openrouter.ai/api/v1",
                    default_headers={
                        "HTTP-Referer": "http://localhost:5176",
                        "X-Title": "Agent Blocks",
                    },
                )
            except ImportError:
                raise ImportError("openai package required: pip install openai")

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()

        messages = inputs.get("messages", [])
        system_prompt = inputs.get("system_prompt", "")
        if not messages:
            msg_text = inputs.get("message", "")
            if msg_text:
                messages = [{"role": "user", "content": msg_text}]
        if system_prompt and messages:
            messages = [{"role": "system", "content": system_prompt}] + messages

        model = self.config.get("model", "deepseek/deepseek-r1-0528:free")
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            response_text = response.choices[0].message.content

            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "openrouter",
                },
                metadata={
                    "tokens_used": getattr(response.usage, "total_tokens", None)
                    if response.usage
                    else None,
                },
            )
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="OpenRouterProviderBlock",
            category="llm",
            description="OpenRouter — hundreds of models including free ones",
            input_ports=["messages", "message", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "api_key": {
                    "type": "string",
                    "description": "OpenRouter API key (or env OPENROUTER_API_KEY)",
                },
                "model": {
                    "type": "string",
                    "default": "deepseek/deepseek-r1-0528:free",
                    "dynamic_source": "openrouter_free",
                    "description": "Pick a free model from OpenRouter",
                },
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000},
            },
            icon="🌐",
            color="#FF6B6B",
            port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"},
        )


# ============================================================================
# VARIANT 7: Copilot CLI (subprocess-based, no API key needed)
# ============================================================================

@BlockRegistry.register
class CopilotCLIProviderBlock(Block):
    """GitHub Copilot via local CLI — uses claude-sonnet-4.5, no API key needed."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self._binary: str | None = None

    def _find_binary(self) -> str | None:
        if self._binary:
            return self._binary
        candidates = [
            os.path.expanduser("~/.local/bin/copilot"),
            os.path.expanduser(
                "~/.config/Code/User/globalStorage/github.copilot-chat/copilotCli/copilot"
            ),
            os.path.expanduser(
                "~/.config/Code - Insiders/User/globalStorage/github.copilot-chat/copilotCli/copilot"
            ),
        ]
        for path in candidates:
            if os.path.isfile(path) and os.access(path, os.X_OK):
                self._binary = path
                return path
        found = shutil.which("copilot")
        if found:
            self._binary = found
        return self._binary

    def _build_env(self) -> Dict[str, str]:
        env = os.environ.copy()
        env.setdefault("COPILOT_HOME", os.path.expanduser("~/.copilot"))
        token = self.config.get("github_token", "")
        if token:
            env["COPILOT_GITHUB_TOKEN"] = token
        return env

    def _messages_to_prompt(self, messages: List[Dict]) -> str:
        lines = [
            "You are GitHub Copilot running inside Agent Blocks.",
            "Respond naturally and helpfully to the latest user message.",
            "Use the prior conversation only as context.",
        ]
        history = []
        for msg in messages:
            content = (msg.get("content") or "").strip()
            role = msg.get("role", "user")
            if not content or role == "system":
                continue
            prefix = "Assistant" if role == "assistant" else "User"
            history.append(f"{prefix}: {content}")
        if history:
            lines.append("Conversation:")
            lines.extend(history)
        lines.append("Reply to the latest user message only.")
        return "\n\n".join(lines)

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        binary = self._find_binary()
        if not binary:
            return BlockResult(
                success=False,
                data={},
                error="Copilot CLI not found. Install: npm install -g @github/copilot && copilot login",
            )

        messages = inputs.get("messages", [])
        system_prompt = inputs.get("system_prompt", "")
        if not messages:
            msg_text = inputs.get("message", "")
            if msg_text:
                messages = [{"role": "user", "content": msg_text}]
        if system_prompt:
            messages = [{"role": "system", "content": system_prompt}] + messages

        prompt = self._messages_to_prompt(messages)

        cmd = [
            binary,
            "--prompt", prompt,
            "--silent",
            "--no-color",
            "--stream", "off",
            "--allow-all",
            "--no-ask-user",
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=self._build_env(),
                timeout=300,
                check=False,
            )
        except FileNotFoundError:
            return BlockResult(
                success=False,
                data={},
                error="npx/node not found. Ensure Node.js is installed.",
            )
        except subprocess.TimeoutExpired:
            return BlockResult(
                success=False,
                data={},
                error="Copilot CLI timed out after 300 seconds.",
            )

        output = (result.stdout or "").strip()
        stderr = (result.stderr or "").strip()

        if result.returncode != 0:
            err = stderr or output or "Copilot CLI exited with non-zero status"
            if "login" in err.lower() or "not authenticated" in err.lower():
                err = "Copilot CLI not authenticated. Run: copilot login"
            return BlockResult(success=False, data={}, error=err)

        return BlockResult(
            success=True,
            data={
                "response": output,
                "model": "default",
                "provider": "copilot_cli",
            },
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="CopilotCLIProviderBlock",
            category="llm",
            description="GitHub Copilot via local CLI — no API key, uses your GH subscription",
            input_ports=["messages", "message", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "model": {
                    "type": "string",
                    "default": "claude-sonnet-4.5",
                    "enum": [
                        "claude-sonnet-4.5",
                        "gpt-4o",
                        "o4-mini",
                        "gemini-2.5-pro",
                    ],
                    "description": "Model to use via Copilot",
                },
                "github_token": {
                    "type": "string",
                    "description": "GitHub token (optional — uses cached auth if logged in)",
                },
            },
            icon="🐙",
            color="#24292e",
            port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"},
        )


# ============================================================================
# VARIANT 8: Groq (OpenAI-compatible, ultra-fast inference)
# ============================================================================

GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "llama-3.2-90b-vision-preview",
    "deepseek-r1-distill-llama-70b",
    "qwen-qwq-32b",
    "mixtral-8x7b-32768",
    "gemma2-9b-it",
    "moonshotai/kimi-k2-instruct",
]


@BlockRegistry.register
class GroqProviderBlock(Block):
    """Groq ultra-fast inference — OpenAI-compatible API."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.client = None

    def _init_client(self):
        if self.client is None:
            try:
                from openai import OpenAI
                self.client = OpenAI(
                    api_key=self.config.get("api_key", os.getenv("GROQ_API_KEY", "")),
                    base_url="https://api.groq.com/openai/v1",
                )
            except ImportError:
                raise ImportError("openai package required: pip install openai")

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._init_client()

        messages = inputs.get("messages", [])
        system_prompt = inputs.get("system_prompt", "")
        if not messages:
            msg_text = inputs.get("message", "")
            if msg_text:
                messages = [{"role": "user", "content": msg_text}]
        if system_prompt and messages:
            messages = [{"role": "system", "content": system_prompt}] + messages

        # Trim messages to context window limit
        max_context = self.config.get("max_context_tokens", 128000)
        if max_context and len(str(messages)) > max_context * 4:
            keep = max(4, len(messages) // 2)
            system_msgs = [m for m in messages if m.get("role") == "system"]
            other_msgs = [m for m in messages if m.get("role") != "system"]
            messages = system_msgs + other_msgs[-keep:]

        model = self.config.get("model", "llama-3.3-70b-versatile")
        temperature = self.config.get("temperature", 0.7)
        max_tokens = self.config.get("max_tokens", 4000)

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            response_text = response.choices[0].message.content

            return BlockResult(
                success=True,
                data={
                    "response": response_text,
                    "model": model,
                    "provider": "groq",
                },
                metadata={
                    "tokens_used": getattr(response.usage, "total_tokens", None)
                    if response.usage
                    else None,
                },
            )
        except Exception as e:
            return BlockResult(success=False, data={}, error=str(e))

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="GroqProviderBlock",
            category="llm",
            description="Groq ultra-fast inference — llama, deepseek, qwen via groq.com",
            input_ports=["messages", "message", "system_prompt"],
            output_ports=["response"],
            config_schema={
                "api_key": {
                    "type": "string",
                    "description": "Groq API key (or env GROQ_API_KEY)",
                },
                "model": {
                    "type": "string",
                    "default": "llama-3.3-70b-versatile",
                    "enum": GROQ_MODELS,
                    "description": "Groq model to use",
                },
                "temperature": {"type": "number", "default": 0.7},
                "max_tokens": {"type": "integer", "default": 4000},
                "max_context_tokens": {
                    "type": "integer",
                    "default": 128000,
                    "description": "Max context window — older messages trimmed beyond this",
                },
            },
            icon="⚡",
            color="#F55036",
            port_types={"messages": "messages", "message": "text", "system_prompt": "text", "response": "text"},
        )
