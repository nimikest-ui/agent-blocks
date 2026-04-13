/**
 * guideBuilder.ts — Given the wizard choices, produce a full Topology
 * with blocks placed left-to-right and correctly wired via joints.
 *
 * Wiring model (not a naïve linear chain):
 *
 *   interface ──► [personality] ──► [classifier] ──► llm ──► [tools] ──► [evaluator]
 *                                                     ▲
 *                                  [memory] ──────────┤  (parallel side-inputs)
 *                                  [retrieval] ────────┘
 *
 *   llm.response ──► interface.response   (feedback loop for chat UIs)
 */
import type { BlockCatalogEntry, Topology, BlockInstance, JointConnection } from '../types';

type StageKey = 'interface' | 'personality' | 'classifier' | 'memory' | 'retrieval' | 'llm' | 'tools' | 'evaluator';

function isSkipped(val: string | undefined): boolean {
  return !val || val === '__skip__';
}

/* ── Output ports of each block that carry a chat message ───────────── */
const MSG_OUT: Record<string, string> = {
  ChatWebUIBlock: 'message',
  CLIOperatorBlock: 'message',
  WebInputBlock: 'message',
  CLIInputBlock: 'message',
};

/* ── Which output port of a block carries the system prompt ──────────── */
const SYSPROMPT_OUT: Record<string, string> = {
  RedTeamAggressivePersonality: 'system_prompt',
  StealthyPersonality: 'system_prompt',
  EducationalPersonality: 'system_prompt',
  BlueTeamDefensivePersonality: 'system_prompt',
  ThoroughAnalystPersonality: 'system_prompt',
  CTFSpeedrunPersonality: 'system_prompt',
};

export function buildTopologyFromGuide(
  choices: Record<string, string>,
  catalog: BlockCatalogEntry[],
): Topology | null {
  const blocks: BlockInstance[] = [];
  const joints: JointConnection[] = [];
  let x = 80;
  let edgeId = 0;
  const X_STEP = 230;

  const stageId: Partial<Record<StageKey, string>> = {};
  const stageType: Partial<Record<StageKey, string>> = {};

  function getPorts(type: string) {
    const entry = catalog.find((c) => c.class_name === type);
    return {
      in: entry?.metadata.input_ports ?? [],
      out: entry?.metadata.output_ports ?? [],
    };
  }

  function addBlock(blockType: string, stage: StageKey, yOffset = 0, config?: Record<string, unknown>) {
    const entry = catalog.find((c) => c.class_name === blockType);
    const id = `${blockType.toLowerCase().replace(/block$/, '').replace(/personality$/, '')}_${blocks.length + 1}`;
    const defaultConfig: Record<string, unknown> = {};
    if (entry?.metadata.config_schema) {
      for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
        if (field.default !== undefined) defaultConfig[key] = field.default;
      }
    }
    blocks.push({
      id,
      type: blockType,
      config: { ...defaultConfig, ...config },
      position: { x, y: 200 + yOffset },
    });
    x += X_STEP;
    stageId[stage] = id;
    stageType[stage] = blockType;
    return id;
  }

  function wire(fromStage: StageKey, toStage: StageKey, outPort: string, inPort: string) {
    const src = stageId[fromStage];
    const tgt = stageId[toStage];
    if (!src || !tgt) return;
    // skip if either port doesn't exist on the block
    const srcPorts = getPorts(stageType[fromStage]!).out;
    const tgtPorts = getPorts(stageType[toStage]!).in;
    if (!srcPorts.includes(outPort) || !tgtPorts.includes(inPort)) return;
    joints.push({ id: `j-${++edgeId}`, source: src, sourcePort: outPort, target: tgt, targetPort: inPort, jointType: 'pipe' });
  }

  function wireRaw(fromId: string, fromType: string, toId: string, toType: string, outPort: string, inPort: string) {
    const srcPorts = getPorts(fromType).out;
    const tgtPorts = getPorts(toType).in;
    if (!srcPorts.includes(outPort) || !tgtPorts.includes(inPort)) return;
    joints.push({ id: `j-${++edgeId}`, source: fromId, sourcePort: outPort, target: toId, targetPort: inPort, jointType: 'pipe' });
  }

  /* ── 1. Interface (required) ────────────────────────────────────── */
  if (!choices.interface || choices.interface === '__skip__') return null;
  addBlock(choices.interface, 'interface');

  /* ── 2. Personality (optional) — same x column as interface offset ── */
  if (!isSkipped(choices.personality)) {
    const savedX = x;
    addBlock(choices.personality, 'personality');
    x = savedX; // personality sits above/below, doesn't advance x on its own
    // Personality is a side-injector, not a serial stage —
    // it contributes system_prompt to LLM. We'll wire it after LLM is placed.
  }

  /* ── 3. Classifier (optional) ───────────────────────────────────── */
  if (!isSkipped(choices.classifier)) {
    const classifierType = choices.classifier.replace('_regex', '').replace('_llm', '');
    const method = choices.classifier.includes('_llm') ? 'llm' : 'regex';
    addBlock(classifierType, 'classifier', 0, { method });
  }

  /* ── 4. LLM (required) ──────────────────────────────────────────── */
  if (!choices.llm || choices.llm === '__skip__') return null;
  addBlock(choices.llm, 'llm');

  /* ── 5. Tools (optional) — same column, below LLM ───────────────── */
  if (!isSkipped(choices.tools)) {
    addBlock(choices.tools, 'tools');
  }

  /* ── 6. Evaluator (optional) ────────────────────────────────────── */
  if (!isSkipped(choices.evaluator)) {
    addBlock(choices.evaluator, 'evaluator');
  }

  /* ── 7. Memory (optional) — place below classifier/llm ──────────── */
  if (!isSkipped(choices.memory)) {
    // Place memory at a y offset so it doesn't overlap the main chain
    const memX = stageId['classifier']
      ? blocks.find((b) => b.id === stageId['classifier'])!.position.x
      : blocks.find((b) => b.id === stageId['llm'])!.position.x;
    const id = `${choices.memory.toLowerCase().replace(/block$/, '')}_${blocks.length + 1}`;
    const entry = catalog.find((c) => c.class_name === choices.memory);
    const defaultConfig: Record<string, unknown> = { action: 'query' };
    if (entry?.metadata.config_schema) {
      for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
        if (field.default !== undefined) defaultConfig[key] = field.default;
      }
    }
    defaultConfig.action = 'query';
    blocks.push({ id, type: choices.memory, config: defaultConfig, position: { x: memX, y: 440 } });
    stageId['memory'] = id;
    stageType['memory'] = choices.memory;
  }

  /* ── 8. Retrieval (optional) — place below memory ───────────────── */
  if (!isSkipped(choices.retrieval)) {
    const retX = stageId['llm'] ? blocks.find((b) => b.id === stageId['llm'])!.position.x : x - X_STEP;
    const id = `${choices.retrieval.toLowerCase().replace(/block$/, '')}_${blocks.length + 1}`;
    const entry = catalog.find((c) => c.class_name === choices.retrieval);
    const defaultConfig: Record<string, unknown> = {};
    if (entry?.metadata.config_schema) {
      for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
        if (field.default !== undefined) defaultConfig[key] = field.default;
      }
    }
    blocks.push({ id, type: choices.retrieval, config: defaultConfig, position: { x: retX, y: stageId['memory'] ? 640 : 440 } });
    stageId['retrieval'] = id;
    stageType['retrieval'] = choices.retrieval;
  }

  /* ══════════════════════════════════════════════════════════════════
     WIRING — stage-aware, not linear chain
     ════════════════════════════════════════════════════════════════ */

  const ifaceType = choices.interface;
  const msgOutPort = MSG_OUT[ifaceType] ?? 'message';

  // Interface → Classifier or Interface → LLM
  if (stageId['classifier']) {
    wireRaw(stageId['interface']!, ifaceType, stageId['classifier']!, stageType['classifier']!, msgOutPort, 'message');
    // Classifier → LLM
    wire('classifier', 'llm', 'message', 'message');
    wire('classifier', 'llm', 'task_type', 'task_type');
  } else {
    wireRaw(stageId['interface']!, ifaceType, stageId['llm']!, stageType['llm']!, msgOutPort, 'message');
  }

  // Personality → LLM (system_prompt side-input, always direct to LLM)
  if (stageId['personality']) {
    const sysPort = SYSPROMPT_OUT[stageType['personality']!] ?? 'system_prompt';
    wireRaw(stageId['personality']!, stageType['personality']!, stageId['llm']!, stageType['llm']!, sysPort, 'system_prompt');
    // Also wire personality message to classifier if present, else LLM
    if (stageId['classifier']) {
      wireRaw(stageId['personality']!, stageType['personality']!, stageId['classifier']!, stageType['classifier']!, 'message', 'message');
    }
    // Feed interface message into personality first
    wireRaw(stageId['interface']!, ifaceType, stageId['personality']!, stageType['personality']!, msgOutPort, 'message');
    // If we already wired interface→classifier above, remove that and re-route through personality
    // Actually: personality→classifier→llm chain is: interface→personality→classifier→llm
    // The interface→classifier wire added above should be replaced by personality→classifier
    if (stageId['classifier']) {
      // Remove the interface→classifier joint we just added and replace with interface→personality→classifier
      const badIdx = joints.findIndex(
        (j) => j.source === stageId['interface'] && j.target === stageId['classifier'],
      );
      if (badIdx !== -1) joints.splice(badIdx, 1);
    } else {
      // Remove the interface→llm message wire (personality is the new first hop)
      const badIdx = joints.findIndex(
        (j) => j.source === stageId['interface'] && j.target === stageId['llm'] && j.sourcePort === msgOutPort,
      );
      if (badIdx !== -1) joints.splice(badIdx, 1);
    }
  }

  // Memory → LLM (context side-input)
  if (stageId['memory']) {
    const memPorts = getPorts(stageType['memory']!);
    const outPort = memPorts.out.includes('results') ? 'results'
      : memPorts.out.includes('context') ? 'context'
      : memPorts.out[0];
    if (outPort) {
      wireRaw(stageId['memory']!, stageType['memory']!, stageId['llm']!, stageType['llm']!, outPort, 'context');
    }
    // Feed query into memory from interface
    const memIn = getPorts(stageType['memory']!).in;
    if (memIn.includes('query')) {
      wireRaw(stageId['interface']!, ifaceType, stageId['memory']!, stageType['memory']!, msgOutPort, 'query');
    }
  }

  // Retrieval → LLM (context side-input)
  if (stageId['retrieval']) {
    const retPorts = getPorts(stageType['retrieval']!);
    const outPort = retPorts.out.includes('context') ? 'context' : retPorts.out[0];
    if (outPort) {
      wireRaw(stageId['retrieval']!, stageType['retrieval']!, stageId['llm']!, stageType['llm']!, outPort, 'context');
    }
    // Feed query from interface into retrieval
    const retIn = retPorts.in;
    const qPort = retIn.includes('query') ? 'query' : retIn.includes('complex_query') ? 'complex_query' : retIn[0];
    if (qPort) {
      wireRaw(stageId['interface']!, ifaceType, stageId['retrieval']!, stageType['retrieval']!, msgOutPort, qPort);
    }
  }

  // LLM → Tools → [Evaluator]
  if (stageId['tools']) {
    wire('llm', 'tools', 'response', 'response');
    if (stageId['evaluator']) {
      wire('tools', 'evaluator', 'stdout', 'response');
    }
  } else if (stageId['evaluator']) {
    // LLM → Evaluator directly
    wire('llm', 'evaluator', 'response', 'response');
  }

  // LLM response → Interface (feedback loop for chat UIs)
  const ifacePorts = getPorts(ifaceType).in;
  if (ifacePorts.includes('response')) {
    wireRaw(stageId['llm']!, stageType['llm']!, stageId['interface']!, ifaceType, 'response', 'response');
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
