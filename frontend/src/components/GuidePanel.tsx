/**
 * GuidePanel — A retro storyteller that walks you through building an AI agent,
 * one pipeline stage at a time. Like an advisor from a classic PC game.
 */
import { useEffect, useState, useMemo } from 'react';
import { X, ChevronRight, ChevronLeft, Rocket } from 'lucide-react';
import { useStore } from '../store';
import { buildTopologyFromGuide } from '../utils/guideBuilder';

/* ── Types ─────────────────────────────────────────────────────────────── */
interface Choice {
  id: string;
  title: string;
  desc: string;
  blockType?: string; // maps to a block class_name
}

interface Chapter {
  key: string;
  title: string;
  narration: string[];
  choices: Choice[];
  allowSkip?: boolean; // "None" option automatically appended
}

/* ── Narrator chapters (the story) ─────────────────────────────────────── */
const CHAPTERS: Chapter[] = [
  {
    key: 'welcome',
    title: 'WELCOME',
    narration: [
      'Welcome to Agent Blocks, operator.',
      "I'll walk you through forging an AI agent — one block at a time. Each stage is a decision that shapes how your agent thinks, remembers, and acts.",
      'By the end, you\'ll have a working pipeline on this canvas.',
    ],
    choices: [
      { id: 'begin', title: 'Let\'s begin', desc: 'Start building your agent' },
    ],
  },
  {
    key: 'interface',
    title: 'INTERFACE',
    narration: [
      'First — how will you talk to your agent?',
      'This is the entry point for every request. The interface block receives your message and passes it downstream through the pipeline.',
    ],
    choices: [
      {
        id: 'ChatWebUIBlock',
        title: 'Browser Chat',
        desc: 'A chat window at localhost:7860. Type messages in your browser, see responses live. Best for quick interactive use.',
        blockType: 'ChatWebUIBlock',
      },
      {
        id: 'CLIOperatorBlock',
        title: 'Terminal Operator',
        desc: 'Rich terminal interface with /help, /export, /exit commands. Best for power users who live in the terminal.',
        blockType: 'CLIOperatorBlock',
      },
      {
        id: 'WebInputBlock',
        title: 'Web API (HTTP)',
        desc: 'REST endpoint that accepts POST requests. Best for integrating with other tools, scripts, or automation pipelines.',
        blockType: 'WebInputBlock',
      },
      {
        id: 'CLIInputBlock',
        title: 'CLI Pipe',
        desc: 'Reads from stdin or a file. Best for batch jobs, piping output from other commands, or scripted workflows.',
        blockType: 'CLIInputBlock',
      },
    ],
  },
  {
    key: 'personality',
    title: 'PERSONALITY',
    narration: [
      'Every agent needs a character.',
      "A personality shapes how your agent thinks — it injects a system prompt, controls temperature (creativity), risk tolerance, and behavior flags. It's the soul of the agent.",
      'Or skip this for a blank slate — a neutral agent with no preset behavior.',
    ],
    choices: [
      {
        id: 'EducationalPersonality',
        title: 'Educational',
        desc: 'Explains everything before and after acting. Shows alternatives. Teaching mode — great for learning. Temperature: 0.6',
        blockType: 'EducationalPersonality',
      },
      {
        id: 'RedTeamAggressivePersonality',
        title: 'Red Team Aggressive',
        desc: 'Fast, bold, no confirmations. Parallel execution, high risk acceptance. Built for offensive security. Temperature: 0.8',
        blockType: 'RedTeamAggressivePersonality',
      },
      {
        id: 'StealthyPersonality',
        title: 'Stealthy',
        desc: 'Slow and careful. Random delays, minimal footprint, confirmation required before every action. Temperature: 0.3',
        blockType: 'StealthyPersonality',
      },
      {
        id: 'BlueTeamDefensivePersonality',
        title: 'Blue Team Defensive',
        desc: 'Generates detection rules, identifies IOCs, suggests mitigations. Purple team capable. Temperature: 0.5',
        blockType: 'BlueTeamDefensivePersonality',
      },
      {
        id: 'ThoroughAnalystPersonality',
        title: 'Thorough Analyst',
        desc: 'Comprehensive scanning, verifies all findings, full documentation. Quality over speed. Temperature: 0.4',
        blockType: 'ThoroughAnalystPersonality',
      },
      {
        id: 'CTFSpeedrunPersonality',
        title: 'CTF Speedrun',
        desc: 'Auto-exploit, common patterns first, 5-minute timeout per challenge. Built for capture-the-flag competitions. Temperature: 0.9',
        blockType: 'CTFSpeedrunPersonality',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'classifier',
    title: 'TASK ANALYSIS',
    narration: [
      'When your message arrives, should the agent figure out what kind of task it is?',
      'The classifier detects categories like recon, web_app, exploitation, crypto, code, etc. This is used by the router to pick the best model for each task type.',
      'Skip this if you only use one model — classification adds value when routing between multiple LLMs.',
    ],
    choices: [
      {
        id: 'TaskClassifierBlock_regex',
        title: 'Regex Classifier',
        desc: 'Instant keyword matching — zero cost, no LLM call. Works well for common task types. Recommended for most setups.',
        blockType: 'TaskClassifierBlock',
      },
      {
        id: 'TaskClassifierBlock_llm',
        title: 'LLM Classifier',
        desc: 'Uses an upstream LLM to classify tasks. More accurate on ambiguous requests, but costs one extra LLM call per message.',
        blockType: 'TaskClassifierBlock',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'memory',
    title: 'MEMORY',
    narration: [
      'Memory lets your agent learn across conversations.',
      "Without memory, every request starts from zero. With memory, the agent recalls what you've discussed, what worked, what failed. Choose a backend based on your needs — or go stateless.",
    ],
    choices: [
      {
        id: 'SQLiteMemoryBlock',
        title: 'SQLite',
        desc: 'Structured storage for episodes and facts. Persistent file on disk. Great balance of simplicity and power. No external deps.',
        blockType: 'SQLiteMemoryBlock',
      },
      {
        id: 'InMemoryBlock',
        title: 'In-Memory',
        desc: 'Python dictionary — fast but gone when you restart. Perfect for testing or sessions that don\'t need long-term recall.',
        blockType: 'InMemoryBlock',
      },
      {
        id: 'ChromaMemoryBlock',
        title: 'ChromaDB (Vector)',
        desc: 'Semantic vector search — finds related memories even with different wording. Needs chromadb + embedding model. Best for large knowledge bases.',
        blockType: 'ChromaMemoryBlock',
      },
      {
        id: 'RedisMemoryBlock',
        title: 'Redis (Cache)',
        desc: 'Blazing fast key-value cache with TTL. Needs a running Redis server. Best for session state, conversation history lists, and distributed setups.',
        blockType: 'RedisMemoryBlock',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'retrieval',
    title: 'KNOWLEDGE (RAG)',
    narration: [
      'Want your agent to reference documents or knowledge bases?',
      'Retrieval-Augmented Generation (RAG) fetches relevant chunks from a document corpus and injects them into the LLM prompt. The model gets context it was never trained on.',
      'Skip this if your agent only needs its built-in knowledge.',
    ],
    choices: [
      {
        id: 'RAGBlock',
        title: 'Simple RAG',
        desc: 'Single-query vector search. Embed documents, query by similarity, inject top results. Good for most use cases.',
        blockType: 'RAGBlock',
      },
      {
        id: 'KAGBlock',
        title: 'Knowledge Graph',
        desc: 'Entity-relationship graph using NetworkX. Navigates connections between concepts. Best for structured, interconnected knowledge.',
        blockType: 'KAGBlock',
      },
      {
        id: 'FlowRAGBlock',
        title: 'FlowRAG (Multi-step)',
        desc: 'Decomposes complex queries into sub-queries, retrieves per sub-query, then re-ranks with cosine similarity. Best for nuanced questions.',
        blockType: 'FlowRAGBlock',
      },
      {
        id: 'HybridSearchBlock',
        title: 'Hybrid Search',
        desc: 'Combines BM25 keyword matching + vector similarity with a tunable alpha weight. Best of both worlds for mixed queries.',
        blockType: 'HybridSearchBlock',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'llm',
    title: 'AI MODEL',
    narration: [
      'The brain of your agent. Which AI model powers the thinking?',
      'This is the core decision — the model that generates responses, reasons about tasks, and drives tool use. Pick based on what you have available right now.',
    ],
    choices: [
      {
        id: 'OllamaProviderBlock',
        title: 'Ollama (Local)',
        desc: 'Run models on your own hardware. Private, free, no internet needed. Uses your downloaded Ollama models.',
        blockType: 'OllamaProviderBlock',
      },
      {
        id: 'XAIGrokProviderBlock',
        title: 'xAI Grok',
        desc: 'Fast reasoning models from xAI. Powerful and affordable. From $0.20/1M tokens (fast) to $2/1M (full). Needs XAI_API_KEY.',
        blockType: 'XAIGrokProviderBlock',
      },
      {
        id: 'OpenRouterProviderBlock',
        title: 'OpenRouter (Free)',
        desc: 'Access free models from DeepSeek, Qwen, Llama, Gemma, and more. No cost. Needs OPENROUTER_API_KEY.',
        blockType: 'OpenRouterProviderBlock',
      },
      {
        id: 'CopilotCLIProviderBlock',
        title: 'Copilot CLI',
        desc: 'GitHub Copilot via local CLI — uses claude-sonnet-4.5, no API key needed. Just your GitHub subscription.',
        blockType: 'CopilotCLIProviderBlock',
      },
    ],
  },
  {
    key: 'tools',
    title: 'TOOL EXECUTION',
    narration: [
      'Should your agent be able to run commands on your system?',
      'Tool execution gives your agent hands — it can run scans, execute scripts, use CLI tools. Without this, the agent is chat-only — it can think but not act.',
      'Choose between a safe whitelisted executor or raw shell power.',
    ],
    choices: [
      {
        id: 'ToolExecutorBlock',
        title: 'Tool Executor (Safe)',
        desc: 'Whitelisted execution — only ~80 known tools allowed. Blocks dangerous patterns (rm -rf /, fork bombs). Optional confirmation prompt.',
        blockType: 'ToolExecutorBlock',
      },
      {
        id: 'ShellExecBlock',
        title: 'Shell Exec (Raw)',
        desc: 'Full shell access — pipes, redirects, loops, anything. Maximum power, no guardrails. Use with caution.',
        blockType: 'ShellExecBlock',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'evaluator',
    title: 'QUALITY CONTROL',
    narration: [
      'Want to grade your agent\'s responses?',
      'The evaluator scores every response on completeness, actionability, accuracy, and safety (0.0 to 1.0). Responses below the threshold can trigger a retry loop.',
      'It also feeds performance data back to the router so it learns which model handles which task best over time.',
    ],
    choices: [
      {
        id: 'EvaluatorBlock',
        title: 'Enable Evaluator',
        desc: 'Scores each response. Default threshold: 0.7. Enables quality gating and router learning. Recommended for serious use.',
        blockType: 'EvaluatorBlock',
      },
    ],
    allowSkip: true,
  },
  {
    key: 'summary',
    title: 'BUILD',
    narration: [
      "Here's your agent blueprint.",
      'Review your choices below. Hit BUILD to place all blocks on the canvas, fully wired and ready to run.',
    ],
    choices: [
      { id: 'build', title: '🚀 BUILD IT', desc: 'Place blocks on canvas and wire them up' },
    ],
  },
];

/* ── Dynamic model loaders ─────────────────────────────────────────────── */
interface DynModel {
  id: string;
  label: string;
}

async function fetchOllamaModels(): Promise<DynModel[]> {
  try {
    const r = await fetch('/api/ollama/models');
    if (!r.ok) return [];
    const data = await r.json();
    if (Array.isArray(data))
      return data.map((m: { name: string; label: string }) => ({
        id: m.name,
        label: m.label || m.name,
      }));
    return [];
  } catch {
    return [];
  }
}

async function fetchOpenRouterModels(): Promise<DynModel[]> {
  try {
    const r = await fetch('/api/openrouter/models');
    if (!r.ok) return [];
    const data = await r.json();
    if (Array.isArray(data))
      return data.map((m: { id: string; label: string; name: string }) => ({
        id: m.id,
        label: m.label || m.name || m.id,
      }));
    return [];
  } catch {
    return [];
  }
}

/* ── Component ─────────────────────────────────────────────────────────── */
export default function GuidePanel() {
  const {
    showGuide,
    toggleGuide,
    guideStep,
    setGuideStep,
    guideChoices,
    setGuideChoice,
    resetGuide,
    addTerminalLine,
    catalog,
  } = useStore();

  const [ollamaModels, setOllamaModels] = useState<DynModel[]>([]);
  const [orModels, setOrModels] = useState<DynModel[]>([]);
  const [modelsLoaded, setModelsLoaded] = useState(false);

  // Fetch dynamic models when we reach the LLM step
  useEffect(() => {
    if (guideStep === 7 && !modelsLoaded) {
      // LLM chapter index
      Promise.all([fetchOllamaModels(), fetchOpenRouterModels()]).then(
        ([ol, or]) => {
          setOllamaModels(ol);
          setOrModels(or);
          setModelsLoaded(true);
        },
      );
    }
  }, [guideStep, modelsLoaded]);

  if (!showGuide) return null;

  const chapter = CHAPTERS[guideStep];
  if (!chapter) return null;

  const currentChoice = guideChoices[chapter.key] ?? '';
  const isLastStep = guideStep === CHAPTERS.length - 1;
  const isSummary = chapter.key === 'summary';

  const canProceed = currentChoice !== '' || chapter.choices.length === 0;

  /* ── Navigation ──────────────────────────────────────────────────── */
  const handleNext = () => {
    if (isSummary && currentChoice === 'build') {
      // BUILD!
      const result = buildTopologyFromGuide(guideChoices, catalog);
      if (result) {
        const { loadTopology } = useStore.getState();
        loadTopology(result);
        addTerminalLine({
          timestamp: Date.now(),
          level: 'success',
          message: `🚀 Agent built: ${result.blocks.length} blocks, ${result.joints.length} joints. Ready to run!`,
        });
        toggleGuide();
      }
      return;
    }
    if (guideStep < CHAPTERS.length - 1) {
      setGuideStep(guideStep + 1);
    }
  };

  const handleBack = () => {
    if (guideStep > 0) setGuideStep(guideStep - 1);
  };

  const handleSkip = () => {
    // Clear choice for this chapter (skip = no block)
    setGuideChoice(chapter.key, '__skip__');
    setGuideStep(guideStep + 1);
  };

  const handleReset = () => {
    resetGuide();
  };

  /* ── Build the summary section for the last step ─────────────────── */
  const summaryLines = useMemo(() => {
    const lines: { label: string; value: string }[] = [];
    for (const ch of CHAPTERS) {
      if (ch.key === 'welcome' || ch.key === 'summary') continue;
      const val = guideChoices[ch.key];
      if (!val || val === '__skip__') {
        lines.push({ label: ch.title, value: '— skipped —' });
      } else {
        const choice = ch.choices.find((c) => c.id === val);
        lines.push({ label: ch.title, value: choice?.title ?? val });
      }
    }
    return lines;
  }, [guideChoices]);

  /* ── Dynamic model info for LLM step ────────────────────────────── */
  const llmInfo = useMemo(() => {
    if (chapter.key !== 'llm') return null;
    const parts: string[] = [];
    if (ollamaModels.length > 0)
      parts.push(
        `Ollama: ${ollamaModels.length} model${ollamaModels.length > 1 ? 's' : ''} downloaded (${ollamaModels.map((m) => m.id).join(', ')})`,
      );
    else parts.push('Ollama: checking for local models...');
    if (orModels.length > 0)
      parts.push(`OpenRouter: ${orModels.length} free models available`);
    return parts;
  }, [chapter.key, ollamaModels, orModels]);

  return (
    <div className="panel w-72 flex flex-col border-l border-terminal-border overflow-hidden h-full">
      {/* Header */}
      <div className="panel-header flex items-center justify-between">
        <span>📖 GUIDE — {chapter.title}</span>
        <button
          onClick={toggleGuide}
          className="text-terminal-muted hover:text-red-alert transition-colors"
          title="Close guide"
        >
          <X size={14} />
        </button>
      </div>

      {/* Progress dots */}
      <div className="guide-progress">
        {CHAPTERS.map((_, i) => (
          <button
            key={i}
            className={`guide-dot ${
              i < guideStep ? 'completed' : i === guideStep ? 'current' : ''
            }`}
            onClick={() => i <= guideStep && setGuideStep(i)}
            title={CHAPTERS[i].title}
          />
        ))}
      </div>

      {/* Scrollable content */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-4">
        {/* Narration text */}
        <div className="guide-narrator" key={guideStep}>
          {chapter.narration.map((line, i) => (
            <p key={i} className="mb-2">
              {line}
            </p>
          ))}
        </div>

        {/* Dynamic model info */}
        {llmInfo && (
          <div className="text-xs space-y-1" style={{ color: '#777' }}>
            {llmInfo.map((line, i) => (
              <p key={i}>↳ {line}</p>
            ))}
          </div>
        )}

        {/* Summary table (last step) */}
        {isSummary && (
          <div className="space-y-0">
            {summaryLines.map((l, i) => (
              <div key={i} className="guide-summary-item">
                <span className="label">{l.label}</span>
                <span className="value">{l.value}</span>
              </div>
            ))}
          </div>
        )}

        {/* Choices */}
        <div className="space-y-2">
          {chapter.choices.map((choice) => (
            <div
              key={choice.id}
              className={`guide-choice ${currentChoice === choice.id ? 'selected' : ''}`}
              onClick={() => {
                setGuideChoice(chapter.key, choice.id);
                // Auto-advance to next step on click (except summary — need explicit BUILD)
                if (!isSummary && guideStep < CHAPTERS.length - 1) {
                  setTimeout(() => setGuideStep(guideStep + 1), 150);
                }
              }}
            >
              <div className="choice-title">{choice.title}</div>
              <div className="choice-desc">{choice.desc}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Navigation footer */}
      <div className="flex items-center gap-2 px-4 py-3 border-t border-terminal-border">
        {guideStep > 0 && (
          <button className="btn flex items-center gap-1 text-xs" onClick={handleBack}>
            <ChevronLeft size={12} /> BACK
          </button>
        )}

        {chapter.allowSkip && currentChoice === '' && (
          <button
            className="btn flex items-center gap-1 text-xs"
            onClick={handleSkip}
            style={{ color: '#777' }}
          >
            SKIP
          </button>
        )}

        <div className="flex-1" />

        {guideStep === 0 && (
          <button
            className="btn text-xs"
            onClick={handleReset}
            style={{ color: '#777' }}
            title="Start over"
          >
            RESET
          </button>
        )}

        <button
          className={`btn flex items-center gap-1 text-xs ${canProceed ? 'btn-active' : ''}`}
          onClick={handleNext}
          disabled={!canProceed}
          style={!canProceed ? { opacity: 0.4, cursor: 'not-allowed' } : {}}
        >
          {isSummary ? (
            <>
              <Rocket size={12} /> BUILD
            </>
          ) : (
            <>
              NEXT <ChevronRight size={12} />
            </>
          )}
        </button>
      </div>
    </div>
  );
}
