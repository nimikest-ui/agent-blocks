import { create } from 'zustand';
import {
  type Node,
  type Edge,
  type OnNodesChange,
  type OnEdgesChange,
  type OnConnect,
  applyNodeChanges,
  applyEdgeChanges,
} from '@xyflow/react';
import type {
  BlockCatalogEntry,
  BlockInstance,
  JointConnection,
  JointType,
  Topology,
  DiagMessage,
  TerminalLine,
  BlueprintTemplate,
} from './types';

/* ── Helpers ───────────────────────────────────────────────────────────── */
let _edgeCounter = 0;
const nextEdgeId = () => `e-${++_edgeCounter}`;
let _nodeCounter = 0;
const nextNodeId = (type: string) => `${type.toLowerCase()}_${++_nodeCounter}`;

/* ── Store shape ───────────────────────────────────────────────────────── */
interface AppState {
  // Block catalog from backend
  catalog: BlockCatalogEntry[];
  catalogLoading: boolean;
  backendConnected: boolean;
  setCatalog: (c: BlockCatalogEntry[]) => void;
  setBackendConnected: (connected: boolean) => void;

  // React Flow nodes / edges
  nodes: Node[];
  edges: Edge[];
  onNodesChange: OnNodesChange;
  onEdgesChange: OnEdgesChange;
  onConnect: OnConnect;

  // Selected node
  selectedNodeId: string | null;
  setSelectedNodeId: (id: string | null) => void;

  // Add / remove blocks
  addBlock: (type: string, position?: { x: number; y: number }) => string;
  removeBlock: (id: string) => void;
  updateBlockConfig: (id: string, config: Record<string, unknown>) => void;

  // Joints (edge data)
  setEdgeJointType: (edgeId: string, jt: JointType) => void;

  // Topology I/O
  loadTopology: (topo: Topology) => void;
  exportTopology: (name?: string) => Topology;
  clearCanvas: () => void;

  // Blueprint mode
  activeBlueprint: BlueprintTemplate | null;
  setActiveBlueprint: (bp: BlueprintTemplate | null) => void;

  // Diagnostics
  diagnostics: DiagMessage[];
  setDiagnostics: (d: DiagMessage[]) => void;
  showDiagnostics: boolean;
  toggleDiagnostics: () => void;

  // Terminal output
  terminalLines: TerminalLine[];
  addTerminalLine: (line: TerminalLine) => void;
  clearTerminal: () => void;
  showTerminal: boolean;
  toggleTerminal: () => void;

  // Execution state
  runningBlockIds: Set<string>;
  setRunningBlock: (id: string, running: boolean) => void;

  // Block runtime metrics (populated from block_end SSE events)
  blockMetrics: Record<string, { avg_latency_ms: number; success_rate: number; calls: number }>;
  setBlockMetrics: (id: string, m: { avg_latency_ms: number; success_rate: number; calls: number }) => void;
  clearBlockMetrics: () => void;

  // Guide wizard
  showGuide: boolean;
  toggleGuide: () => void;
  guideStep: number;
  setGuideStep: (n: number) => void;
  guideChoices: Record<string, string>;
  setGuideChoice: (key: string, value: string) => void;
  resetGuide: () => void;
}

export const useStore = create<AppState>((set, get) => ({
  /* ── Catalog ─────────────────────────────────────────────────────────── */
  catalog: [],
  catalogLoading: true,
  backendConnected: false,
  setCatalog: (catalog) => set({ catalog, catalogLoading: false }),
  setBackendConnected: (connected) => set({ backendConnected: connected }),

  /* ── React Flow ──────────────────────────────────────────────────────── */
  nodes: [],
  edges: [],
  onNodesChange: (changes) =>
    set({ nodes: applyNodeChanges(changes, get().nodes) }),
  onEdgesChange: (changes) =>
    set({ edges: applyEdgeChanges(changes, get().edges) }),
  onConnect: (connection) => {
    const edge: Edge = {
      ...connection,
      id: nextEdgeId(),
      source: connection.source,
      target: connection.target,
      type: 'joint',
      data: { jointType: 'pipe' as JointType },
    };
    set({ edges: [...get().edges, edge] });
  },

  /* ── Selection ───────────────────────────────────────────────────────── */
  selectedNodeId: null,
  setSelectedNodeId: (id) => set({ selectedNodeId: id }),

  /* ── Block CRUD ──────────────────────────────────────────────────────── */
  addBlock: (type, position) => {
    const catalog = get().catalog;
    const entry = catalog.find((c) => c.class_name === type);
    if (!entry) return '';
    const id = nextNodeId(type);
    const defaultConfig: Record<string, unknown> = {};
    for (const [key, field] of Object.entries(entry.metadata.config_schema)) {
      if (field.default !== undefined) defaultConfig[key] = field.default;
    }
    const node: Node = {
      id,
      type: 'blockNode',
      position: position ?? { x: 200 + Math.random() * 400, y: 100 + Math.random() * 400 },
      data: {
        blockType: type,
        meta: entry.metadata,
        config: defaultConfig,
      },
    };
    set({ nodes: [...get().nodes, node] });
    return id;
  },

  removeBlock: (id) =>
    set({
      nodes: get().nodes.filter((n) => n.id !== id),
      edges: get().edges.filter((e) => e.source !== id && e.target !== id),
      selectedNodeId: get().selectedNodeId === id ? null : get().selectedNodeId,
    }),

  updateBlockConfig: (id, config) =>
    set({
      nodes: get().nodes.map((n) =>
        n.id === id ? { ...n, data: { ...n.data, config } } : n,
      ),
    }),

  /* ── Joint type ──────────────────────────────────────────────────────── */
  setEdgeJointType: (edgeId, jt) =>
    set({
      edges: get().edges.map((e) =>
        e.id === edgeId ? { ...e, data: { ...e.data, jointType: jt } } : e,
      ),
    }),

  /* ── Topology I/O ────────────────────────────────────────────────────── */
  loadTopology: (topo) => {
    const catalog = get().catalog;
    const nodes: Node[] = topo.blocks.map((b, i) => {
      const entry = catalog.find((c) => c.class_name === b.type);
      return {
        id: b.id,
        type: 'blockNode',
        position: b.position ?? { x: 100 + (i % 4) * 250, y: 80 + Math.floor(i / 4) * 200 },
        data: {
          blockType: b.type,
          meta: entry?.metadata ?? {
            name: b.type,
            category: 'unknown',
            description: '',
            input_ports: [],
            output_ports: [],
            config_schema: {},
            icon: '📦',
            color: '#4A90E2',
          },
          config: b.config,
        },
      };
    });
    const edges: Edge[] = topo.joints.map((j, i) => ({
      id: j.id || `e-${i}`,
      source: j.source,
      sourceHandle: j.sourcePort,
      target: j.target,
      targetHandle: j.targetPort,
      type: 'joint',
      data: { jointType: j.jointType || 'pipe' },
    }));
    _nodeCounter = nodes.length;
    _edgeCounter = edges.length;
    set({ nodes, edges, selectedNodeId: null });
  },

  exportTopology: (name) => {
    const { nodes, edges } = get();
    const blocks: BlockInstance[] = nodes.map((n) => ({
      id: n.id,
      type: n.data.blockType as string,
      config: (n.data.config as Record<string, unknown>) ?? {},
      position: n.position,
    }));
    const joints: JointConnection[] = edges.map((e) => ({
      id: e.id,
      source: e.source,
      sourcePort: e.sourceHandle ?? 'output',
      target: e.target,
      targetPort: e.targetHandle ?? 'input',
      jointType: (e.data?.jointType as JointType) ?? 'pipe',
    }));
    return {
      name: name ?? 'untitled',
      version: '1.0.0',
      description: '',
      author: 'agent-blocks',
      tags: [],
      blocks,
      joints,
      settings: {},
    };
  },

  clearCanvas: () => set({ nodes: [], edges: [], selectedNodeId: null }),

  /* ── Blueprint ───────────────────────────────────────────────────────── */
  activeBlueprint: null,
  setActiveBlueprint: (bp) => set({ activeBlueprint: bp }),

  /* ── Diagnostics ─────────────────────────────────────────────────────── */
  diagnostics: [],
  setDiagnostics: (d) => set({ diagnostics: d }),
  showDiagnostics: false,
  toggleDiagnostics: () => set({ showDiagnostics: !get().showDiagnostics }),

  /* ── Terminal ────────────────────────────────────────────────────────── */
  terminalLines: [],
  addTerminalLine: (line) =>
    set({ terminalLines: [...get().terminalLines.slice(-500), line] }),
  clearTerminal: () => set({ terminalLines: [] }),
  showTerminal: false,
  toggleTerminal: () => set({ showTerminal: !get().showTerminal }),

  /* ── Execution ───────────────────────────────────────────────────────── */
  runningBlockIds: new Set(),
  setRunningBlock: (id, running) => {
    const next = new Set(get().runningBlockIds);
    running ? next.add(id) : next.delete(id);
    set({ runningBlockIds: next });
  },

  /* ── Block metrics — populated from block_end SSE events ─────────────── */
  blockMetrics: {},
  setBlockMetrics: (id, m) =>
    set({ blockMetrics: { ...get().blockMetrics, [id]: m } }),
  clearBlockMetrics: () => set({ blockMetrics: {} }),

  /* ── Guide wizard ──────────────────────────────────────────────────── */
  showGuide: false,
  toggleGuide: () => {
    const next = !get().showGuide;
    if (next) set({ selectedNodeId: null }); // deselect node when opening guide
    set({ showGuide: next });
  },
  guideStep: 0,
  setGuideStep: (n) => set({ guideStep: n }),
  guideChoices: {},
  setGuideChoice: (key, value) =>
    set({ guideChoices: { ...get().guideChoices, [key]: value } }),
  resetGuide: () => set({ guideStep: 0, guideChoices: {} }),
}));
