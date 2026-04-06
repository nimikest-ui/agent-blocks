# Complete Block Inventory

## 🎯 Quick Reference Guide

### Available Block Types

```
📥 INPUT BLOCKS (2)
├── CLIInputBlock         - Command-line interface input
└── WebInputBlock         - HTTP/WebSocket input

🧠 LLM PROVIDER BLOCKS (4)
├── OpenAIProviderBlock   - OpenAI SDK (Grok, OpenRouter, OpenAI)
├── AnthropicProviderBlock- Anthropic SDK (Claude)
├── LiteLLMProviderBlock  - Universal router (100+ providers)
└── OllamaProviderBlock   - Local inference

💾 MEMORY BLOCKS (4)
├── ChromaMemoryBlock     - Vector DB (semantic search)
├── SQLiteMemoryBlock     - Relational DB (structured data)
├── RedisMemoryBlock      - Fast cache (session state)
└── InMemoryBlock         - Python dict (ephemeral)

🎭 PERSONALITY BLOCKS (6)
├── RedTeamAggressivePersonality  - Fast & loud
├── StealthyPersonality           - Slow & silent
├── EducationalPersonality        - Teach while testing
├── BlueTeamDefensivePersonality  - Purple team mindset
├── ThoroughAnalystPersonality    - Complete coverage
└── CTFSpeedrunPersonality        - Competition optimized

⚙️ PROCESSING BLOCKS (6)
├── TaskClassifierBlock    - Identify task type
├── SmartRouterBlock       - Provider selection
├── EvaluatorBlock         - Quality scoring
├── DecomposerBlock        - Break down complex tasks
├── ToolExecutorBlock      - Execute Kali tools
└── ParserBlock            - Parse structured output

🎛️ CONTROL BLOCKS (5)
├── LoopBlock             - Retry until condition
├── ForkBlock             - Parallel execution
├── SwitchBlock           - Conditional routing
├── BufferBlock           - Queue + rate limit
└── BroadcastBlock        - Fire-and-forget

📤 OUTPUT BLOCKS (4)
├── FormatterBlock        - Format response
├── StreamBlock           - SSE streaming
├── AuditLogBlock         - Append-only logging
└── MetricsBlock          - Performance tracking
```

---

## 🚀 5-Minute Setup

### 1. Install

```bash
cd agent-blocks
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: Install Ollama for local LLMs
curl https://ollama.ai/install.sh | sh
ollama pull llama3
```

### 2. Configure

```bash
# Create .env file
cat > .env << EOF
GROK_API_KEY=your-grok-key-here
OPENAI_API_KEY=your-openai-key-here
ANTHROPIC_API_KEY=your-claude-key-here
EOF
```

### 3. Test

```python
# test_basic.py
from blocks.base import BlockRegistry
from blocks.personalities import RedTeamAggressivePersonality
from blocks.llm_providers import OllamaProviderBlock

# Create blocks
personality = RedTeamAggressivePersonality("p1", {})
llm = OllamaProviderBlock("llm1", {"model": "llama3"})

# Connect
personality.connect("prompt", llm, "messages")

# Run
result = personality.execute({"message": "What tools should I use to scan a network?"})
print(result.data)
```

```bash
python test_basic.py
```

---

## 🎨 Visual Composer Quick Start

```bash
# Start composer
python composer/app.py

# Navigate to http://localhost:5000
```

### Composer Interface

```
┌─────────────────────────────────────────────────────────┐
│  Agent-Nimi Composer                    [Save] [Run]     │
├─────────────┬───────────────────────────────────────────┤
│             │                                           │
│  📦 Blocks   │           Canvas                          │
│             │                                           │
│  📥 Input    │     ┌──────────────┐                      │
│  🧠 LLM      │     │ Personality  │                      │
│  💾 Memory   │     │ (Aggressive) │                      │
│  🎭 Personal.│     └───────┬──────┘                      │
│  ⚙️ Process  │             │ PIPE                        │
│  🎛️ Control  │     ┌───────▼──────┐                      │
│  📤 Output   │     │    Grok LLM  │                      │
│             │     └───────┬──────┘                      │
│             │             │ LOOP ↻                       │
│             │     ┌───────▼──────┐                      │
│  🔧 Joints   │     │ Tool Exec   │                      │
│  │ Pipe     │     └───────┬──────┘                      │
│  ├─┤ Fork   │             │ FORK                        │
│  ⎇ Switch   │     ┌───────┼──────┬──────┐              │
│  ↻ Loop     │     │       │      │      │              │
│  ◉ Buffer   │  ┌──▼──┐ ┌──▼──┐ ┌──▼──┐              │
│  ├┬┤ Bcast   │  │Mem  │ │Audit│ │Eval │              │
│             │  └─────┘ └─────┘ └─────┘              │
└─────────────┴───────────────────────────────────────────┘
```

---

## 📊 Pre-built Topologies

### 1. **fast_local.yaml** - Local-only, no API costs
```yaml
Personality: CTFSpeedrun
LLM: Ollama (llama3)
Memory: InMemory
Speed: ⚡⚡⚡ | Cost: $0.00
```

### 2. **stealthy_cloud.yaml** - APT simulation
```yaml
Personality: Stealthy
LLM: Grok (slow timing)
Memory: ChromaDB (persistent)
Stealth: 🔇🔇🔇 | Speed: 🐌
```

### 3. **professional.yaml** - Client deliverable
```yaml
Personality: ThoroughAnalyst
LLM: Claude (comprehensive)
Memory: SQLite + Chroma
Documentation: Full | Quality: ⭐⭐⭐⭐⭐
```

### 4. **multi_provider.yaml** - Resilient fallback
```yaml
Router: SmartRouter
Providers: Grok → Claude → Ollama
Reliability: 99.9% uptime
```

---

## 🔍 Tool Catalog Quick Reference

### Most Used Tools by Category

**Reconnaissance:**
```python
nmap        # Network scanning (ports, services, OS)
masscan     # Ultra-fast port scanner
dnsenum     # DNS enumeration
whois       # Domain registration info
theHarvester# OSINT email/subdomain gathering
```

**Web Application:**
```python
gobuster    # Directory brute-forcing
ffuf        # Fast web fuzzer
nikto       # Web vulnerability scanner
sqlmap      # Automated SQL injection
burpsuite   # Intercepting proxy
```

**Exploitation:**
```python
metasploit  # Exploit framework
searchsploit# Exploit database search
hydra       # Network login cracker
john        # Password hash cracker
hashcat     # GPU password cracker
```

**Post-Exploitation:**
```python
mimikatz    # Windows credential dumping
impacket    # SMB/WMI exploitation
bloodhound  # AD attack path mapping
empire      # Post-exploitation framework
```

---

## 🎯 Decision Matrix: Which Setup?

| Scenario | Topology | Personality | LLM | Memory |
|----------|----------|-------------|-----|--------|
| **CTF Competition** | fast_local.yaml | CTFSpeedrun | Ollama | InMemory |
| **Client Pentest** | professional.yaml | ThoroughAnalyst | Claude | SQLite+Chroma |
| **APT Simulation** | stealthy_cloud.yaml | Stealthy | Grok | Chroma |
| **Training Lab** | educational.yaml | Educational | Claude | SQLite |
| **Purple Team** | detection_test.yaml | BlueTeamDefensive | Grok | Redis |
| **Quick Scan** | fast_local.yaml | RedTeamAggressive | Ollama | InMemory |

---

## 🧪 Testing Different Configs

```python
# benchmark.py
from composer.executor import Executor

topologies = [
    "topologies/fast_local.yaml",
    "topologies/professional.yaml",
    "topologies/stealthy_cloud.yaml"
]

task = "Enumerate all services on 192.168.1.0/24"

for topo in topologies:
    executor = Executor.load(topo)
    result = executor.run({"message": task})
    
    print(f"\n{topo}:")
    print(f"  Time: {result.metadata['latency']:.2f}s")
    print(f"  Quality: {result.metadata['quality']:.2f}")
    print(f"  Cost: ${result.metadata['cost']:.4f}")
    print(f"  Tools Used: {len(result.metadata['tools'])}")
```

---

## 🔧 Common Customizations

### Change LLM Model
```yaml
# In topology YAML
grok:
  type: OpenAIProviderBlock
  config:
    model: grok-2  # ← Change this
```

### Add Memory Persistence
```yaml
memory:
  type: ChromaMemoryBlock  # ← Change from InMemoryBlock
  config:
    persist_directory: /opt/agent/memory
```

### Enable Tool Confirmation
```yaml
tool_exec:
  type: ToolExecutorBlock
  config:
    confirmation_required: true  # ← Ask before dangerous actions
```

### Adjust Personality Aggression
```yaml
personality:
  type: RedTeamAggressivePersonality
  config:
    temperature: 0.5  # ← Lower = more conservative
```

---

## 📚 Next Steps

1. **Explore Examples**: `cd examples/ && python example_scan.py`
2. **Read Tool Catalog**: `python -c "from tools.catalog import catalog; catalog.search('your_tool')"`
3. **Build Custom Topology**: Use visual composer or write YAML
4. **Contribute**: Add new personalities, tools, or blocks

---

## 💡 Tips

- **Start Simple**: Use `fast_local.yaml` to understand the system
- **A/B Test**: Run same task through 2-3 configs, compare results
- **Monitor Costs**: Cloud LLMs can get expensive - use Ollama for experimentation
- **Use Audit Logs**: Every action is logged - great for report writing
- **Stealth vs Speed**: Never both - choose based on engagement rules
- **Tool Catalog**: Search by keywords - it knows 130+ tools

---

## 🐛 Troubleshooting

**"Module not found: chromadb"**
```bash
pip install chromadb
```

**"Ollama connection refused"**
```bash
ollama serve  # Start Ollama server
```

**"Grok API key invalid"**
```bash
echo 'GROK_API_KEY=your-key' >> .env
```

**"Topology validation failed"**
- Check YAML syntax
- Verify all block types exist
- Ensure input/output ports match

---

For full documentation, see [README.md](README.md)
