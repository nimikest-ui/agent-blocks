/* ── Fallback block catalog (used when Flask backend is unreachable) ── */
import type { BlockCatalogEntry } from '../types';

export const FALLBACK_CATALOG: BlockCatalogEntry[] = [
  // ── LLM Providers ──────────────────────────────────────────────────
  {
    class_name: 'OpenAIProviderBlock',
    metadata: {
      name: 'OpenAI Provider',
      category: 'llm',
      description: 'Query OpenAI GPT models (gpt-4o, gpt-4o-mini, etc.)',
      input_ports: ['prompt', 'system_prompt', 'context'],
      output_ports: ['response', 'usage'],
      config_schema: {
        model: { type: 'string', default: 'gpt-4o-mini', enum: ['gpt-4o', 'gpt-4o-mini', 'gpt-4.1', 'gpt-4.1-mini'], description: 'Model name' },
        temperature: { type: 'number', default: 0.7, description: 'Sampling temperature' },
        max_tokens: { type: 'integer', default: 2048, description: 'Max output tokens' },
        api_key: { type: 'string', description: 'OpenAI API key (or env OPENAI_API_KEY)' },
      },
      icon: '🧠',
      color: '#10A37F',
    },
  },
  {
    class_name: 'AnthropicProviderBlock',
    metadata: {
      name: 'Anthropic Provider',
      category: 'llm',
      description: 'Query Anthropic Claude models',
      input_ports: ['prompt', 'system_prompt', 'context'],
      output_ports: ['response', 'usage'],
      config_schema: {
        model: { type: 'string', default: 'claude-sonnet-4-20250514', enum: ['claude-sonnet-4-20250514', 'claude-opus-4-20250514', 'claude-3-5-haiku-20241022'], description: 'Model name' },
        temperature: { type: 'number', default: 0.7 },
        max_tokens: { type: 'integer', default: 2048 },
      },
      icon: '🤖',
      color: '#D97706',
    },
  },
  {
    class_name: 'LiteLLMProviderBlock',
    metadata: {
      name: 'LiteLLM Provider',
      category: 'llm',
      description: 'Universal LLM gateway — any model via LiteLLM',
      input_ports: ['prompt', 'system_prompt'],
      output_ports: ['response', 'usage'],
      config_schema: {
        model: { type: 'string', default: 'gpt-4o-mini', description: 'Model identifier' },
        api_base: { type: 'string', description: 'Custom API base URL' },
      },
      icon: '🔌',
      color: '#6366F1',
    },
  },
  {
    class_name: 'OllamaProviderBlock',
    metadata: {
      name: 'Ollama Provider',
      category: 'llm',
      description: 'Local LLM via Ollama — uses your downloaded models',
      input_ports: ['messages', 'message', 'system_prompt'],
      output_ports: ['response'],
      config_schema: {
        model: { type: 'string', default: 'llama3', dynamic_source: 'ollama', description: 'Pick from your downloaded Ollama models' },
        base_url: { type: 'string', default: 'http://localhost:11434', description: 'Ollama server URL' },
        temperature: { type: 'number', default: 0.7 },
      },
      icon: '🦙',
      color: '#8B5CF6',
    },
  },
  {
    class_name: 'XAIGrokProviderBlock',
    metadata: {
      name: 'xAI Grok',
      category: 'llm',
      description: 'xAI Grok — fast reasoning models via x.ai API',
      input_ports: ['messages', 'message', 'system_prompt'],
      output_ports: ['response'],
      config_schema: {
        api_key: { type: 'string', description: 'xAI API key (or env XAI_API_KEY)' },
        model: {
          type: 'string',
          default: 'grok-4-1-fast-non-reasoning  ($0.20 / $0.50)',
          enum: [
            'grok-4-1-fast-non-reasoning  ($0.20 / $0.50)',
            'grok-4-1-fast-reasoning  ($0.20 / $0.50)',
            'grok-4.20-0309-non-reasoning  ($2.00 / $6.00)',
            'grok-4.20-0309-reasoning  ($2.00 / $6.00)',
            'grok-4.20-multi-agent-0309  ($2.00 / $6.00)',
          ],
          description: 'Grok model — prices shown as input / output per 1M tokens',
        },
        temperature: { type: 'number', default: 0.7 },
        max_tokens: { type: 'integer', default: 4000 },
      },
      icon: '⚡',
      color: '#1DA1F2',
    },
  },
  {
    class_name: 'OpenRouterProviderBlock',
    metadata: {
      name: 'OpenRouter',
      category: 'llm',
      description: 'OpenRouter — hundreds of models including free ones',
      input_ports: ['messages', 'message', 'system_prompt'],
      output_ports: ['response'],
      config_schema: {
        api_key: { type: 'string', description: 'OpenRouter API key (or env OPENROUTER_API_KEY)' },
        model: { type: 'string', default: 'deepseek/deepseek-r1-0528:free', dynamic_source: 'openrouter_free', description: 'Pick a free model from OpenRouter' },
        temperature: { type: 'number', default: 0.7 },
        max_tokens: { type: 'integer', default: 4000 },
      },
      icon: '🌐',
      color: '#FF6B6B',
    },
  },
  {
    class_name: 'CopilotCLIProviderBlock',
    metadata: {
      name: 'Copilot CLI',
      category: 'llm',
      description: 'GitHub Copilot via local CLI — no API key, uses your GH subscription',
      input_ports: ['messages', 'message', 'system_prompt'],
      output_ports: ['response'],
      config_schema: {
        model: {
          type: 'string',
          default: 'claude-sonnet-4.5',
          enum: ['claude-sonnet-4.5', 'gpt-4o', 'o4-mini', 'gemini-2.5-pro'],
          description: 'Model to use via Copilot',
        },
        github_token: { type: 'string', description: 'GitHub token (optional)' },
      },
      icon: '🐙',
      color: '#24292e',
    },
  },
  // ── Memory ─────────────────────────────────────────────────────────
  {
    class_name: 'ChromaMemoryBlock',
    metadata: {
      name: 'Chroma Memory',
      category: 'memory',
      description: 'Vector memory storage via ChromaDB',
      input_ports: ['action', 'content', 'query', 'metadata'],
      output_ports: ['results', 'status'],
      config_schema: {
        collection_name: { type: 'string', default: 'default', description: 'Collection name' },
        persist_directory: { type: 'string', default: './chroma_data' },
        n_results: { type: 'integer', default: 5 },
      },
      icon: '🧠',
      color: '#8B5CF6',
    },
  },
  {
    class_name: 'SQLiteMemoryBlock',
    metadata: {
      name: 'SQLite Memory',
      category: 'memory',
      description: 'Structured memory via SQLite database',
      input_ports: ['action', 'data', 'query'],
      output_ports: ['results', 'status'],
      config_schema: {
        db_path: { type: 'string', default: ':memory:', description: 'Database path' },
      },
      icon: '💾',
      color: '#0EA5E9',
    },
  },
  {
    class_name: 'RedisMemoryBlock',
    metadata: {
      name: 'Redis Memory',
      category: 'memory',
      description: 'Fast key-value + pub/sub memory via Redis',
      input_ports: ['action', 'key', 'value', 'query'],
      output_ports: ['results', 'status'],
      config_schema: {
        host: { type: 'string', default: 'localhost' },
        port: { type: 'integer', default: 6379 },
      },
      icon: '⚡',
      color: '#DC2626',
    },
  },
  {
    class_name: 'InMemoryBlock',
    metadata: {
      name: 'In-Memory',
      category: 'memory',
      description: 'Simple in-process memory (dict-based)',
      input_ports: ['action', 'key', 'value', 'query'],
      output_ports: ['results', 'status'],
      config_schema: {},
      icon: '📋',
      color: '#6B7280',
    },
  },
  // ── Personalities ──────────────────────────────────────────────────
  {
    class_name: 'RedTeamAggressivePersonality',
    metadata: {
      name: 'Red Team Aggressive',
      category: 'personality',
      description: 'Aggressive offensive security personality',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '🔴',
      color: '#EF4444',
    },
  },
  {
    class_name: 'StealthyPersonality',
    metadata: {
      name: 'Stealth Mode',
      category: 'personality',
      description: 'Low-noise, evasive personality',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '🥷',
      color: '#374151',
    },
  },
  {
    class_name: 'EducationalPersonality',
    metadata: {
      name: 'Educational',
      category: 'personality',
      description: 'Teaching-focused, explains everything',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '📚',
      color: '#3B82F6',
    },
  },
  {
    class_name: 'BlueTeamDefensivePersonality',
    metadata: {
      name: 'Blue Team Defensive',
      category: 'personality',
      description: 'Defensive security & hardening persona',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '🔵',
      color: '#2563EB',
    },
  },
  {
    class_name: 'ThoroughAnalystPersonality',
    metadata: {
      name: 'Thorough Analyst',
      category: 'personality',
      description: 'Deep methodical analysis personality',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '🔬',
      color: '#8B5CF6',
    },
  },
  {
    class_name: 'CTFSpeedrunPersonality',
    metadata: {
      name: 'CTF Speedrun',
      category: 'personality',
      description: 'Fast CTF challenge solver personality',
      input_ports: ['task', 'context'],
      output_ports: ['system_prompt', 'personality_config'],
      config_schema: {},
      icon: '🏁',
      color: '#F59E0B',
    },
  },
  // ── Input ──────────────────────────────────────────────────────────
  {
    class_name: 'CLIInputBlock',
    metadata: {
      name: 'CLI Input',
      category: 'input',
      description: 'Read user input from command line',
      input_ports: [],
      output_ports: ['message'],
      config_schema: {
        prompt: { type: 'string', default: '> ', description: 'Input prompt text' },
        multiline: { type: 'boolean', default: false },
        error_on_empty: { type: 'boolean', default: true },
      },
      icon: '⌨️',
      color: '#10B981',
    },
  },
  {
    class_name: 'WebInputBlock',
    metadata: {
      name: 'Web Input',
      category: 'input',
      description: 'Accept input via HTTP/webhook endpoint',
      input_ports: [],
      output_ports: ['message', 'metadata'],
      config_schema: {
        port: { type: 'integer', default: 8080 },
        endpoint: { type: 'string', default: '/input' },
      },
      icon: '🌐',
      color: '#06B6D4',
    },
  },
  // ── Processing ─────────────────────────────────────────────────────
  {
    class_name: 'TaskClassifierBlock',
    metadata: {
      name: 'Task Classifier',
      category: 'processing',
      description: 'Classify input into task categories (10 types)',
      input_ports: ['message'],
      output_ports: ['task_type', 'confidence', 'metadata'],
      config_schema: {},
      icon: '🏷️',
      color: '#F59E0B',
    },
  },
  {
    class_name: 'SmartRouterBlock',
    metadata: {
      name: 'Smart Router',
      category: 'processing',
      description: 'Route tasks to best handler with learning',
      input_ports: ['task_type', 'context', 'feedback'],
      output_ports: ['routed', 'provider', 'stats'],
      config_schema: {
        default_routing: { type: 'object', description: 'Default task→provider map' },
        stats_file: { type: 'string', description: 'Path for router stats persistence' },
      },
      icon: '🔀',
      color: '#EC4899',
    },
  },
  {
    class_name: 'EvaluatorBlock',
    metadata: {
      name: 'Evaluator',
      category: 'processing',
      description: 'Score and evaluate agent responses',
      input_ports: ['task', 'response', 'context'],
      output_ports: ['score', 'feedback', 'breakdown'],
      config_schema: {
        weights: { type: 'object', description: 'Scoring weights' },
      },
      icon: '📊',
      color: '#14B8A6',
    },
  },
  {
    class_name: 'DecomposerBlock',
    metadata: {
      name: 'Task Decomposer',
      category: 'processing',
      description: 'Break complex tasks into subtasks',
      input_ports: ['task'],
      output_ports: ['subtasks', 'plan'],
      config_schema: {
        max_subtasks: { type: 'integer', default: 10 },
      },
      icon: '🧩',
      color: '#A855F7',
    },
  },
  // ── Actions ────────────────────────────────────────────────────────
  {
    class_name: 'ToolExecutorBlock',
    metadata: {
      name: 'Tool Executor',
      category: 'action',
      description: 'Execute whitelisted security tools (80+)',
      input_ports: ['tool_name', 'command', 'args'],
      output_ports: ['result', 'exit_code', 'stderr'],
      config_schema: {
        timeout: { type: 'integer', default: 120, description: 'Command timeout (seconds)' },
        sandbox: { type: 'boolean', default: true },
      },
      icon: '🔧',
      color: '#F97316',
    },
  },
  {
    class_name: 'ShellExecBlock',
    metadata: {
      name: 'Shell Executor',
      category: 'action',
      description: 'Execute arbitrary shell commands (with safety checks)',
      input_ports: ['command', 'stdin'],
      output_ports: ['result', 'exit_code', 'stderr'],
      config_schema: {
        shell: { type: 'string', default: '/bin/bash', enum: ['/bin/bash', '/bin/sh', '/bin/zsh'] },
        timeout: { type: 'integer', default: 60 },
        working_dir: { type: 'string', default: '/tmp' },
      },
      icon: '💻',
      color: '#64748B',
    },
  },
  // ── Retrieval ──────────────────────────────────────────────────────
  {
    class_name: 'RAGBlock',
    metadata: {
      name: 'RAG Retrieval',
      category: 'retrieval',
      description: 'Retrieval-Augmented Generation via ChromaDB + SentenceTransformer',
      input_ports: ['query', 'documents'],
      output_ports: ['results', 'context'],
      config_schema: {
        collection: { type: 'string', default: 'default' },
        n_results: { type: 'integer', default: 5 },
        model_name: { type: 'string', default: 'all-MiniLM-L6-v2' },
      },
      icon: '🔍',
      color: '#8B5CF6',
    },
  },
  {
    class_name: 'KAGBlock',
    metadata: {
      name: 'Knowledge Graph',
      category: 'retrieval',
      description: 'Knowledge-Augmented Generation via NetworkX graph',
      input_ports: ['query', 'entities'],
      output_ports: ['results', 'subgraph'],
      config_schema: {
        max_hops: { type: 'integer', default: 2 },
      },
      icon: '🕸️',
      color: '#6366F1',
    },
  },
  {
    class_name: 'FlowRAGBlock',
    metadata: {
      name: 'Flow RAG',
      category: 'retrieval',
      description: 'Multi-step RAG: decompose → retrieve → rerank → synthesize',
      input_ports: ['query'],
      output_ports: ['results', 'trace'],
      config_schema: {
        n_results: { type: 'integer', default: 10 },
        rerank_top_k: { type: 'integer', default: 5 },
      },
      icon: '🌊',
      color: '#0EA5E9',
    },
  },
  {
    class_name: 'HybridSearchBlock',
    metadata: {
      name: 'Hybrid Search',
      category: 'retrieval',
      description: 'BM25 + Vector search with reciprocal rank fusion',
      input_ports: ['query', 'documents'],
      output_ports: ['results'],
      config_schema: {
        alpha: { type: 'number', default: 0.5, description: 'Vector vs BM25 weight (0=BM25, 1=vector)' },
        top_k: { type: 'integer', default: 10 },
      },
      icon: '🔎',
      color: '#14B8A6',
    },
  },
  // ── Browser ────────────────────────────────────────────────────────
  {
    class_name: 'BrowserControlBlock',
    metadata: {
      name: 'Browser Control',
      category: 'browser',
      description: 'Control headless browser via Playwright (20+ actions)',
      input_ports: ['action', 'url', 'selector', 'value'],
      output_ports: ['page', 'result', 'screenshot'],
      config_schema: {
        headless: { type: 'boolean', default: true },
        browser_type: { type: 'string', default: 'chromium', enum: ['chromium', 'firefox', 'webkit'] },
        timeout: { type: 'integer', default: 30000 },
      },
      icon: '🌐',
      color: '#2563EB',
    },
  },
  {
    class_name: 'BrowserLoginBlock',
    metadata: {
      name: 'Browser Login',
      category: 'browser',
      description: 'Authenticate to web apps: form, OAuth, 2FA (TOTP)',
      input_ports: ['action', 'site_config', 'credentials', 'session_name'],
      output_ports: ['result'],
      config_schema: {
        headless: { type: 'boolean', default: true },
        browser_type: { type: 'string', default: 'chromium' },
      },
      icon: '🔐',
      color: '#EF4444',
    },
  },
  {
    class_name: 'BrowserStealthBlock',
    metadata: {
      name: 'Browser Stealth',
      category: 'browser',
      description: 'Anti-detection browser with UA rotation, JS stealth, fingerprint randomization',
      input_ports: ['action', 'url', 'selector', 'value'],
      output_ports: ['page', 'result', 'screenshot'],
      config_schema: {
        headless: { type: 'boolean', default: true },
        browser_type: { type: 'string', default: 'chromium', enum: ['chromium', 'firefox', 'webkit'] },
        stealth_profile: { type: 'string', default: 'medium', enum: ['low', 'medium', 'high'] },
        timezone: { type: 'string', default: 'America/New_York' },
      },
      icon: '🥷',
      color: '#374151',
    },
  },
  // ── Vision ─────────────────────────────────────────────────────────
  {
    class_name: 'ScreenCaptureBlock',
    metadata: {
      name: 'Screen Capture',
      category: 'vision',
      description: 'Capture screenshots via mss (region/window/monitor)',
      input_ports: ['region', 'monitor'],
      output_ports: ['base64_data', 'file_path', 'dimensions'],
      config_schema: {},
      icon: '📸',
      color: '#F59E0B',
    },
  },
  {
    class_name: 'VisionAnalysisBlock',
    metadata: {
      name: 'Vision Analysis',
      category: 'vision',
      description: 'Analyze images via GPT-4o / Claude vision models',
      input_ports: ['base64_data', 'prompt', 'action'],
      output_ports: ['analysis', 'elements', 'raw_response'],
      config_schema: {
        provider: { type: 'string', default: 'openai', enum: ['openai', 'anthropic'] },
        model: { type: 'string', default: 'gpt-4o' },
        max_tokens: { type: 'integer', default: 2048 },
      },
      icon: '👁️',
      color: '#8B5CF6',
    },
  },
  {
    class_name: 'VisualAgentBlock',
    metadata: {
      name: 'Visual Agent',
      category: 'vision',
      description: 'Goal-driven visual agent: capture → analyze → act loop',
      input_ports: ['goal', 'browser_page', 'screen_analysis'],
      output_ports: ['action_log', 'completed', 'step_count'],
      config_schema: {
        max_steps: { type: 'integer', default: 25 },
        llm_config: { type: 'object', description: 'LLM provider config for decision making' },
      },
      icon: '🤖',
      color: '#EC4899',
    },
  },
  // ── GitHub ─────────────────────────────────────────────────────────
  {
    class_name: 'GitHubToolBlock',
    metadata: {
      name: 'GitHub API',
      category: 'github',
      description: 'Interact with GitHub API (40+ actions via PyGithub)',
      input_ports: ['action', 'repo', 'params'],
      output_ports: ['result'],
      config_schema: {
        token: { type: 'string', description: 'GitHub personal access token' },
      },
      icon: '🐙',
      color: '#6366F1',
    },
  },
  {
    class_name: 'TopReposBlock',
    metadata: {
      name: 'Top Repos',
      category: 'github',
      description: 'Curated catalog of 50 security & AI repos with search/recommend',
      input_ports: ['query', 'category', 'action'],
      output_ports: ['results', 'recommendations'],
      config_schema: {},
      icon: '⭐',
      color: '#F59E0B',
    },
  },
  // ── Logging ────────────────────────────────────────────────────────
  {
    class_name: 'BrowserLoggerBlock',
    metadata: {
      name: 'Browser Logger',
      category: 'logging',
      description: 'Log browser sessions: SQLite, HAR export, HTML reports',
      input_ports: ['playwright_page', 'session_id', 'goal'],
      output_ports: ['session_id', 'log_path', 'report_path'],
      config_schema: {
        db_path: { type: 'string', default: '/tmp/browser_sessions.db' },
        output_dir: { type: 'string', default: '/tmp/browser_reports' },
      },
      icon: '📊',
      color: '#14B8A6',
    },
  },
  // ── Operator ───────────────────────────────────────────────────────
  {
    class_name: 'ChatWebUIBlock',
    metadata: {
      name: 'Chat Web UI',
      category: 'input',
      description:
        'Browser-based chat: Flask-SocketIO server for operator↔agent conversation with WebSocket push.',
      input_ports: ['response', 'system_prompt'],
      output_ports: ['message', 'conversation_history'],
      config_schema: {
        port: { type: 'integer', default: 7860 },
        host: { type: 'string', default: '127.0.0.1' },
        title: { type: 'string', default: 'Agent Chat' },
        theme: { type: 'string', default: 'terminal', enum: ['terminal', 'dark', 'light'] },
        auth_token: { type: 'string', default: '' },
        history_size: { type: 'integer', default: 100 },
        system_greeting: { type: 'string', default: '🟢 Agent online. How can I help?' },
      },
      icon: '💬',
      color: '#7C3AED',
    },
  },
  {
    class_name: 'CLIOperatorBlock',
    metadata: {
      name: 'CLI Operator',
      category: 'input',
      description:
        'Rich terminal chat interface with prompt_toolkit: coloured output, slash commands, history support.',
      input_ports: ['response', 'system_prompt'],
      output_ports: ['message', 'command'],
      config_schema: {
        prompt_symbol: { type: 'string', default: '▶ ' },
        agent_color: {
          type: 'string',
          default: 'green',
          enum: ['green', 'cyan', 'yellow', 'red', 'magenta', 'blue', 'white'],
        },
        history_file: { type: 'string', default: '' },
        max_history: { type: 'integer', default: 500 },
        show_timestamps: { type: 'boolean', default: true },
      },
      icon: '🖥️',
      color: '#1E293B',
    },
  },
];
