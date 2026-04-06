/* ── Random Topology Generator ("Chaos Mode") ─────────────────────────── */
import type { BlockCatalogEntry } from '../types';
import type { Topology } from '../types';

const CHAOS_NAMES = [
  'midnight_crawler', 'ghost_recon', 'data_typhoon', 'neural_swarm',
  'shadow_pipeline', 'quantum_mesh', 'cyber_hydra', 'deep_scanner',
  'red_phoenix', 'black_mantis', 'omega_cascade', 'phantom_weaver',
  'iron_spider', 'dark_nexus', 'void_runner',
];

/**
 * Generate a random valid topology from the available block catalog.
 * Ensures at least 1 input, 1-2 processing, 1-3 action blocks, and valid wiring.
 */
export function generateRandomTopology(catalog: BlockCatalogEntry[]): Topology {
  const name = pick(CHAOS_NAMES);
  const byCategory = groupBy(catalog, (c) => c.metadata.category);

  // Pick random blocks with constraints
  const blocks: Array<{ id: string; type: string; config: Record<string, unknown>; position: { x: number; y: number } }> = [];
  let col = 0;

  // 1. Input (1)
  const inputs = byCategory.get('input') ?? [];
  if (inputs.length > 0) {
    const inp = pick(inputs);
    blocks.push(makeBlock(inp, col));
    col++;
  }

  // 2. Processing (1-2)
  const processing = [
    ...(byCategory.get('processing') ?? []),
  ];
  const procCount = randInt(1, Math.min(2, processing.length));
  for (let i = 0; i < procCount; i++) {
    blocks.push(makeBlock(pick(processing), col));
    col++;
  }

  // 3. Middle blocks — random from retrieval, memory, personality, llm (1-3)
  const midPool = [
    ...(byCategory.get('retrieval') ?? []),
    ...(byCategory.get('memory') ?? []),
    ...(byCategory.get('llm') ?? []),
    ...(byCategory.get('personality') ?? []),
  ];
  const midCount = randInt(1, Math.min(3, midPool.length));
  for (let i = 0; i < midCount; i++) {
    blocks.push(makeBlock(pick(midPool), col));
    col++;
  }

  // 4. Action blocks (1-2)
  const actions = [
    ...(byCategory.get('action') ?? []),
    ...(byCategory.get('browser') ?? []),
    ...(byCategory.get('vision') ?? []),
    ...(byCategory.get('github') ?? []),
  ];
  const actCount = randInt(1, Math.min(2, actions.length));
  for (let i = 0; i < actCount; i++) {
    blocks.push(makeBlock(pick(actions), col));
    col++;
  }

  // 5. Maybe logging (30% chance)
  const logging = byCategory.get('logging') ?? [];
  if (logging.length > 0 && Math.random() < 0.3) {
    blocks.push(makeBlock(pick(logging), col));
    col++;
  }

  // Wire sequentially (PIPE) with some random FORK/SWITCH sprinkled in
  const jointTypes: Array<'pipe' | 'fork' | 'switch'> = ['pipe', 'pipe', 'pipe', 'pipe', 'fork', 'switch'];
  const joints = [];
  for (let i = 0; i < blocks.length - 1; i++) {
    const srcMeta = catalog.find((c) => c.class_name === blocks[i].type)?.metadata;
    const tgtMeta = catalog.find((c) => c.class_name === blocks[i + 1].type)?.metadata;
    const srcPort = srcMeta?.output_ports[0] ?? 'output';
    const tgtPort = tgtMeta?.input_ports[0] ?? 'input';
    joints.push({
      id: `e-chaos-${i}`,
      source: blocks[i].id,
      sourcePort: srcPort,
      target: blocks[i + 1].id,
      targetPort: tgtPort,
      jointType: pick(jointTypes),
    });
  }

  // Maybe add a cross-connection (20% chance)
  if (blocks.length > 3 && Math.random() < 0.2) {
    const from = randInt(0, blocks.length - 3);
    const to = randInt(from + 2, blocks.length - 1);
    const srcMeta = catalog.find((c) => c.class_name === blocks[from].type)?.metadata;
    const tgtMeta = catalog.find((c) => c.class_name === blocks[to].type)?.metadata;
    if (srcMeta && tgtMeta && srcMeta.output_ports.length > 0 && tgtMeta.input_ports.length > 0) {
      joints.push({
        id: `e-chaos-cross`,
        source: blocks[from].id,
        sourcePort: srcMeta.output_ports[Math.min(1, srcMeta.output_ports.length - 1)],
        target: blocks[to].id,
        targetPort: tgtMeta.input_ports[Math.min(1, tgtMeta.input_ports.length - 1)],
        jointType: 'fork' as const,
      });
    }
  }

  return {
    name,
    version: '1.0.0',
    description: `Randomly generated chaos topology: ${name}`,
    author: 'chaos-mode',
    tags: ['random', 'chaos', name],
    blocks,
    joints,
    settings: {},
  };
}

/* ── Helpers ───────────────────────────────────────────────────────────── */
function pick<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

function randInt(min: number, max: number): number {
  return min + Math.floor(Math.random() * (max - min + 1));
}

function groupBy<T>(arr: T[], key: (item: T) => string): Map<string, T[]> {
  const map = new Map<string, T[]>();
  for (const item of arr) {
    const k = key(item);
    if (!map.has(k)) map.set(k, []);
    map.get(k)!.push(item);
  }
  return map;
}

let _chaosCounter = 0;
function makeBlock(
  entry: BlockCatalogEntry,
  column: number,
): { id: string; type: string; config: Record<string, unknown>; position: { x: number; y: number } } {
  _chaosCounter++;
  const defaultConfig: Record<string, unknown> = {};
  for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
    if ((field as { default?: unknown }).default !== undefined) {
      defaultConfig[key] = (field as { default: unknown }).default;
    }
  }
  const row = Math.random() < 0.5 ? 0 : 1;
  return {
    id: `${entry.class_name.toLowerCase()}_${_chaosCounter}`,
    type: entry.class_name,
    config: defaultConfig,
    position: {
      x: 100 + column * 260,
      y: 80 + row * 180 + Math.random() * 60,
    },
  };
}
