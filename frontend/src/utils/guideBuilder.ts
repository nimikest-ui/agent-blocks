/**
 * guideBuilder.ts — Given the wizard choices, produce a full Topology
 * with blocks placed left-to-right and correctly wired via joints.
 */
import type { BlockCatalogEntry, Topology, BlockInstance, JointConnection } from '../types';

/* ── Port mapping: which output port connects to which input port ────── */
const PORT_MAP: Record<string, { outPort: string; inPort: string }[]> = {
  // Interface → Personality
  'input→personality': [{ outPort: 'message', inPort: 'message' }],
  // Interface → Classifier (no personality)
  'input→classifier': [{ outPort: 'message', inPort: 'message' }],
  // Interface → LLM (minimal: no classifier, no personality)
  'input→llm': [{ outPort: 'message', inPort: 'message' }],
  // Personality → Classifier
  'personality→classifier': [
    { outPort: 'message', inPort: 'message' },
  ],
  // Personality → LLM (no classifier)
  'personality→llm': [
    { outPort: 'message', inPort: 'message' },
    { outPort: 'system_prompt', inPort: 'system_prompt' },
  ],
  // Classifier → LLM
  'classifier→llm': [
    { outPort: 'message', inPort: 'message' },
    { outPort: 'task_type', inPort: 'task_type' },
  ],
  // Memory (recall) → LLM
  'memory→llm': [{ outPort: 'results', inPort: 'context' }],
  // Retrieval → LLM
  'retrieval→llm': [{ outPort: 'context', inPort: 'context' }],
  // LLM → ToolExecutor
  'llm→tools': [{ outPort: 'response', inPort: 'response' }],
  // LLM → Evaluator
  'llm→evaluator': [{ outPort: 'response', inPort: 'response' }],
  // ToolExecutor → Evaluator
  'tools→evaluator': [{ outPort: 'stdout', inPort: 'response' }],
};

/* ── Stage ordering for layout ──────────────────────────────────────── */
const STAGE_ORDER = [
  'interface',
  'personality',
  'classifier',
  'memory',
  'retrieval',
  'llm',
  'tools',
  'evaluator',
] as const;

/* ── Choice key → block category ────────────────────────────────────── */
type StageKey = (typeof STAGE_ORDER)[number];

function isSkipped(val: string | undefined): boolean {
  return !val || val === '__skip__';
}

export function buildTopologyFromGuide(
  choices: Record<string, string>,
  catalog: BlockCatalogEntry[],
): Topology | null {
  const blocks: BlockInstance[] = [];
  const joints: JointConnection[] = [];
  let x = 80;
  const Y_CENTER = 200;
  const X_STEP = 220;
  let edgeId = 0;

  // Map stage keys to block IDs for wiring
  const stageBlocks: Partial<Record<StageKey, string>> = {};

  /* ── Helper: add a block ──────────────────────────────────────────── */
  const addBlock = (blockType: string, stage: StageKey, config?: Record<string, unknown>) => {
    const entry = catalog.find((c) => c.class_name === blockType);
    const id = `${blockType.toLowerCase()}_${blocks.length + 1}`;

    // Build default config from schema
    const defaultConfig: Record<string, unknown> = {};
    if (entry?.metadata.config_schema) {
      for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
        if ((field as Record<string, unknown>).default !== undefined) {
          defaultConfig[key] = (field as Record<string, unknown>).default;
        }
      }
    }

    blocks.push({
      id,
      type: blockType,
      config: { ...defaultConfig, ...config },
      position: { x, y: Y_CENTER },
    });
    x += X_STEP;
    stageBlocks[stage] = id;
    return id;
  };

  /* ── Helper: wire two blocks ──────────────────────────────────────── */
  const wire = (sourceId: string, targetId: string, sourcePort: string, targetPort: string) => {
    joints.push({
      id: `j-${++edgeId}`,
      source: sourceId,
      sourcePort,
      target: targetId,
      targetPort,
      jointType: 'pipe',
    });
  };

  /* ── 1. Interface (required) ──────────────────────────────────────── */
  const ifaceType = choices.interface;
  if (!ifaceType || ifaceType === '__skip__') return null; // interface is required
  addBlock(ifaceType, 'interface');

  /* ── 2. Personality (optional) ────────────────────────────────────── */
  if (!isSkipped(choices.personality)) {
    addBlock(choices.personality, 'personality');
  }

  /* ── 3. Classifier (optional) ─────────────────────────────────────── */
  if (!isSkipped(choices.classifier)) {
    const classifierType = choices.classifier.replace('_regex', '').replace('_llm', '');
    const method = choices.classifier.includes('_llm') ? 'llm' : 'regex';
    addBlock(classifierType, 'classifier', { method });
  }

  /* ── 4. Memory recall (optional) ───────────────────────────────── */
  if (!isSkipped(choices.memory)) {
    addBlock(choices.memory, 'memory', { action: 'query' });
  }

  /* ── 5. Retrieval (optional) ──────────────────────────────────────── */
  if (!isSkipped(choices.retrieval)) {
    addBlock(choices.retrieval, 'retrieval');
  }

  /* ── 6. LLM Provider (required) ──────────────────────────────────── */
  if (!choices.llm || choices.llm === '__skip__') return null;
  addBlock(choices.llm, 'llm');

  /* ── 7. Tool Execution (optional) ────────────────────────────────── */
  if (!isSkipped(choices.tools)) {
    addBlock(choices.tools, 'tools');
  }

  /* ── 8. Evaluator (optional) ──────────────────────────────────────── */
  if (!isSkipped(choices.evaluator)) {
    addBlock(choices.evaluator, 'evaluator');
  }

  /* ── Now wire everything in order ────────────────────────────────── */
  // Build the chain: figure out which stages actually exist
  const activeStages = STAGE_ORDER.filter((s) => stageBlocks[s]);

  for (let i = 0; i < activeStages.length - 1; i++) {
    const from = activeStages[i];
    const to = activeStages[i + 1];
    const fromId = stageBlocks[from]!;
    const toId = stageBlocks[to]!;

    // Try to find specific port mapping
    const mapKey = `${from}→${to}`;
    const mapping = PORT_MAP[mapKey];

    if (mapping) {
      for (const { outPort, inPort } of mapping) {
        wire(fromId, toId, outPort, inPort);
      }
    } else {
      // Fallback: generic message→message or response→response wire
      const fromEntry = catalog.find(
        (c) => c.class_name === blocks.find((b) => b.id === fromId)?.type,
      );
      const toEntry = catalog.find(
        (c) => c.class_name === blocks.find((b) => b.id === toId)?.type,
      );
      const outPorts = fromEntry?.metadata.output_ports ?? ['output'];
      const inPorts = toEntry?.metadata.input_ports ?? ['input'];

      // Prefer message→message, then response→response, then first→first
      if (outPorts.includes('message') && inPorts.includes('message')) {
        wire(fromId, toId, 'message', 'message');
      } else if (outPorts.includes('response') && inPorts.includes('response')) {
        wire(fromId, toId, 'response', 'response');
      } else if (outPorts.includes('message') && inPorts.includes('messages')) {
        wire(fromId, toId, 'message', 'messages');
      } else {
        wire(fromId, toId, outPorts[0], inPorts[0]);
      }
    }
  }

  return {
    name: 'guided-agent',
    version: '1.0.0',
    description: 'Agent built with the guided wizard',
    author: 'agent-blocks-guide',
    tags: ['guided'],
    blocks,
    joints,
    settings: {},
  };
}
