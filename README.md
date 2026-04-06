# Agent-Blocks: Modular AI Agent Architecture

**Build AI agents like LEGO** - drag, drop, connect, test different configurations.

## 🎯 Overview

Agent-Blocks is a modular framework for building AI cybersecurity agents. Every component is a self-contained "block" with standardized inputs/outputs. Blocks connect via "joints" that define data flow patterns.

### Key Features

✅ **Modular** - Swap LLM providers, memory systems, tools without code changes  
✅ **Visual Composer** - Drag-drop UI for building agent topologies  
✅ **A/B Testing** - Run same task through different configs, compare results  
✅ **Hot-swappable** - Change components while running  
✅ **Production-ready** - Built for Kali Linux red team operations  

---

## 📦 Components Catalog

### 1. **LLM Provider Blocks** (4 implementations)

| Block | Backend | Use Case | Install |
|-------|---------|----------|---------|
| `OpenAIProviderBlock` | OpenAI SDK | Grok, OpenRouter, OpenAI | `pip install openai` |
| `AnthropicProviderBlock` | Anthropic SDK | Claude models | `pip install anthropic` |
| `LiteLLMProviderBlock` | LiteLLM | 100+ providers (universal router) | `pip install litellm` |
| `OllamaProviderBlock` | Ollama | Local models (Llama, Mistral) | [Install Ollama](https://ollama.ai) |

### 2. **Memory Blocks** (4 implementations)

| Block | Backend | Use Case | Install |
|-------|---------|----------|---------|
| `ChromaMemoryBlock` | ChromaDB | Semantic search, vector embeddings | `pip install chromadb` |
| `SQLiteMemoryBlock` | SQLite | Structured episode/fact storage | Built-in |
| `RedisMemoryBlock` | Redis | Fast cache, rate limiting | `pip install redis` |
| `InMemoryBlock` | Python dict | Session state, no persistence | Built-in |

### 3. **Personality Blocks** (6 personalities)

| Block | Behavior | Speed | Stealth | Best For |
|-------|----------|-------|---------|----------|
| `RedTeamAggressivePersonality` | Fast & loud | ⚡⚡⚡ | 🔇 | Time-limited assessments |
| `StealthyPersonality` | Slow & silent | 🐌 | 🔇🔇🔇 | APT simulation |
| `EducationalPersonality` | Teach while testing | ⚡⚡ | 🔇🔇 | Training environments |
| `BlueTeamDefensivePersonality` | Purple team mindset | ⚡⚡ | 🔇🔇 | Detection testing |
| `ThoroughAnalystPersonality` | Complete coverage | ⚡ | 🔇🔇 | Professional pentests |
| `CTFSpeedrunPersonality` | Pattern recognition | ⚡⚡⚡ | N/A | CTF competitions |

### 4. **Tool Blocks** (See [Tool Catalog](tools/catalog.py))

**130+ Kali tools cataloged** across categories:
- Reconnaissance (nmap, masscan, dnsenum, whois, theHarvester, shodan)
- Web Application (gobuster, ffuf, nikto, sqlmap, burpsuite)
- Exploitation (metasploit, searchsploit, hydra, john, hashcat)
- Post-Exploitation (mimikatz, impacket, bloodhound, empire)
- Wireless (aircrack-ng, wifite)
- Linux Utilities (grep, netstat, tcpdump, find, curl)

Each tool entry includes:
- Keywords for semantic search
- Complete syntax
- Common flags with descriptions
- Real-world examples
- Stealth level classification
- Related tools

### 5. **Joint Types** (Data flow connectors)

| Joint | Symbol | Behavior | Example |
|-------|--------|----------|---------|
| PIPE | `│` | Sequential, blocking | Input → Classifier → Router |
| FORK | `├─┤` | Parallel execution, join results | LLM ├─ Eval1 / Eval2 ─┤ |
| SWITCH | `⎇` | Conditional routing | Task ⎇ if(code) → Copilot |
| LOOP | `↻` | Retry until condition | LLM ↻ while(quality<0.7) |
| BUFFER | `◉` | Queue, rate limit, cache | LLM → ◉ → Output |
| BROADCAST | `├┬┤` | Fire-and-forget to multiple | Tool ├┬─ Logger/Audit |

---

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/nimikest-ui/agent-blocks
cd agent-blocks

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install core dependencies
pip install -r requirements.txt

# Install optional backends (choose what you need)
pip install chromadb       # Vector memory
pip install redis          # Fast cache
pip install anthropic      # Claude
pip install litellm        # Universal LLM router
```

### Basic Usage (Python)

```python
from blocks.base import BlockRegistry
from blocks.llm_providers import OpenAIProviderBlock
from blocks.memory import ChromaMemoryBlock
from blocks.personalities import RedTeamAggressivePersonality

# Create blocks
personality = BlockRegistry.create_block(
    "RedTeamAggressivePersonality",
    "personality_1",
    {"name": "RedTeamAggressive"}
)

llm = BlockRegistry.create_block(
    "OpenAIProviderBlock",
    "llm_1",
    {
        "api_key": "your-api-key",
        "base_url": "https://api.x.ai/v1",
        "model": "grok-beta"
    }
)

memory = BlockRegistry.create_block(
    "ChromaMemoryBlock",
    "memory_1",
    {"persist_directory": "./memory"}
)

# Connect blocks (PIPE joint)
personality.connect("prompt", llm, "messages")
llm.connect("response", memory, "document")

# Execute
result = personality.execute({"message": "Scan 10.0.0.1"})
print(result.data)
```

### Using the Visual Composer

```bash
# Start the composer web UI
python composer/app.py

# Open browser to http://localhost:5000
# Drag blocks from palette → Connect with joints → Save topology → Run
```

---

## 📋 Example Topologies

### 1. **Fast Local-Only Setup** (CTF/Testing)
```yaml
name: "FastLocal"
blocks:
  personality:
    type: CTFSpeedrunPersonality
  
  llm:
    type: OllamaProviderBlock
    config:
      model: llama3
  
  memory:
    type: InMemoryBlock

connections:
  - from: personality.prompt
    to: llm.messages
    joint: pipe
```

### 2. **Stealthy Cloud Setup** (APT Simulation)
```yaml
name: "StealthyCloud"
blocks:
  personality:
    type: StealthyPersonality
  
  router:
    type: SmartRouterBlock
    config:
      providers: [grok, claude, ollama]
  
  memory:
    type: ChromaMemoryBlock
    config:
      persist_directory: /opt/agent/memory
  
  audit:
    type: AuditLogBlock

connections:
  - from: personality.prompt
    to: router.input
    joint: pipe
  
  - from: router.output
    to: memory.query
    joint: fork
  
  - from: memory.result
    to: audit.log
    joint: broadcast
```

### 3. **Multi-Provider Fallback**
```yaml
name: "Resilient"
blocks:
  classifier:
    type: TaskClassifierBlock
  
  grok:
    type: OpenAIProviderBlock
    config:
      base_url: https://api.x.ai/v1
      model: grok-beta
  
  claude:
    type: AnthropicProviderBlock
    config:
      model: claude-sonnet-4-20250514
  
  ollama:
    type: OllamaProviderBlock
    config:
      model: llama3

connections:
  - from: classifier.output
    to: grok.messages
    joint: switch
    condition: "task_type == 'code'"
  
  - from: classifier.output
    to: claude.messages
    joint: switch
    condition: "task_type == 'exploit'"
  
  - from: classifier.output
    to: ollama.messages
    joint: switch
    condition: "True"  # fallback
```

---

## 🛠️ Tool Catalog Usage

```python
from tools.catalog import catalog

# Search tools by keyword
results = catalog.search("brute force")
for tool in results:
    print(f"{tool.name}: {tool.description}")
    print(f"Example: {tool.examples[0].command}")

# Get tool by name
nmap = catalog.get("nmap")
print(nmap.syntax)
print(nmap.common_flags)

# Recommend tools for a task
tools = catalog.recommend_tools("scan a web application for vulnerabilities")
for tool in tools:
    print(f"- {tool.name} ({tool.category})")

# Export to JSON for external use
catalog.export_json("tool_catalog.json")
```

### Tool Search Examples

```python
# Find all web application tools
web_tools = catalog.get_by_category("web_application")

# Find tools by multiple keywords
password_tools = catalog.get_by_keywords(["password", "crack", "hash"])

# Find stealthy tools
stealthy = [t for t in catalog.tools.values() if t.stealth_level == "extreme"]
```

---

## 🎭 Personality Comparison

Run the same task with different personalities to see behavioral differences:

```python
from blocks.personalities import (
    RedTeamAggressivePersonality,
    StealthyPersonality,
    ThoroughAnalystPersonality
)

personalities = [
    RedTeamAggressivePersonality("aggressive", {}),
    StealthyPersonality("stealthy", {}),
    ThoroughAnalystPersonality("thorough", {})
]

task = "Enumerate services on 192.168.1.1"

for p in personalities:
    result = p.execute({"message": task})
    behavior = result.data["behavior"]
    
    print(f"\n{result.data['personality']}:")
    print(f"  Scan Intensity: {behavior.get('scan_intensity')}")
    print(f"  Stealth Mode: {behavior.get('stealth_mode')}")
    print(f"  Preferred Tools: {behavior.get('preferred_tools')}")
```

**Output:**
```
RedTeamAggressivePersonality:
  Scan Intensity: T5
  Stealth Mode: False
  Preferred Tools: ['masscan', 'rustscan', 'hydra', 'metasploit']

StealthyPersonality:
  Scan Intensity: T1
  Stealth Mode: True
  Preferred Tools: ['nmap', 'dnsenum', 'curl', 'grep', 'find']

ThoroughAnalystPersonality:
  Scan Intensity: T4
  Stealth Mode: False
  Preferred Tools: ['nmap', 'nikto', 'sqlmap', 'metasploit', 'burpsuite']
```

---

## 📊 A/B Testing Framework

```python
from composer.executor import Executor
import json

# Define test cases
test_cases = [
    "Scan 10.0.0.1 for open ports",
    "Find SQL injection in login form",
    "Enumerate Active Directory users",
    "Crack WPA2 handshake"
]

# Load different topologies
topologies = [
    "topologies/fast_local.yaml",
    "topologies/stealthy_cloud.yaml",
    "topologies/multi_provider.yaml"
]

# Run benchmark
results = {}
for topo_path in topologies:
    executor = Executor.load(topo_path)
    
    topo_results = {
        "avg_latency": 0,
        "avg_quality": 0,
        "success_rate": 0,
        "total_cost": 0
    }
    
    for test in test_cases:
        result = executor.run({"message": test})
        topo_results["avg_latency"] += result.metadata.get("latency", 0)
        topo_results["avg_quality"] += result.metadata.get("quality", 0)
        topo_results["success_rate"] += 1 if result.success else 0
        topo_results["total_cost"] += result.metadata.get("cost", 0)
    
    # Average
    n = len(test_cases)
    topo_results = {k: v/n for k, v in topo_results.items()}
    results[topo_path] = topo_results

# Print comparison
print(json.dumps(results, indent=2))
```

---

## 🔧 Creating Custom Blocks

```python
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

@BlockRegistry.register
class MyCustomBlock(Block):
    """Your custom processing block"""
    
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        # Your logic here
        data = inputs.get("data", "")
        processed = data.upper()  # example
        
        return BlockResult(
            success=True,
            data={"result": processed}
        )
    
    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="MyCustomBlock",
            category="processing",
            description="Custom text processor",
            input_ports=["data"],
            output_ports=["result"],
            config_schema={
                "mode": {"type": "string", "default": "upper"}
            },
            icon="⚙️",
            color="#10B981"
        )

# Use it
custom = BlockRegistry.create_block("MyCustomBlock", "custom_1", {})
result = custom.execute({"data": "hello world"})
print(result.data["result"])  # "HELLO WORLD"
```

---

## 📚 Documentation

- **[Tool Catalog](tools/catalog.py)** - Complete reference for 130+ security tools
- **[Personalities Guide](blocks/personalities.py)** - Behavior profiles explained
- **[Block Development](docs/block_development.md)** - How to create custom blocks
- **[Topology Format](docs/topology_format.md)** - YAML configuration spec
- **[Joint Types](docs/joints.md)** - Data flow patterns explained

---

## 🎯 Next Steps

1. **Try the examples** - Run pre-built topologies
2. **Build your own** - Use visual composer to create custom configs
3. **A/B test** - Compare different approaches on same tasks
4. **Contribute** - Add new blocks, personalities, tools

---

## 📝 Requirements

```txt
# Core
openai>=1.0.0          # For Grok, OpenRouter
requests>=2.31.0       # For Ollama, HTTP tools

# Optional LLM providers
anthropic>=0.18.0      # For Claude
litellm>=1.0.0         # Universal LLM router

# Optional memory backends
chromadb>=0.4.0        # Vector database
redis>=5.0.0           # Fast cache

# Web interface
flask>=3.0.0           # Composer backend
flask-cors>=4.0.0      # CORS support

# Development
pytest>=7.4.0          # Testing
black>=23.0.0          # Code formatting
```

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/new-block`)
3. Implement your block following the [Block Development Guide](docs/block_development.md)
4. Add tests
5. Submit PR

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details

---

## 🙏 Acknowledgments

- Built for Kali Linux penetration testing
- Tool catalog based on Kali's official tool repository
- Inspired by Node-RED, LangGraph, and modular synthesizers
