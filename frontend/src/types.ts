/* ── TypeScript interfaces for agent-blocks visual composer ──────────── */

// Mirror of Python JointType enum
export type JointType = 'pipe' | 'fork' | 'switch' | 'loop' | 'buffer' | 'broadcast';

// Mirror of Python BlockMetadata dataclass
export interface BlockMetadata {
  name: string;
  category: string;       // input | processing | memory | action | control | output | retrieval | browser | vision | github | logging | personality | llm
  description: string;
  input_ports: string[];
  output_ports: string[];
  config_schema: Record<string, ConfigField>;
  icon: string;           // emoji
  color: string;          // hex
  port_types?: Record<string, string>;  // port_name → PORT_TYPES constant
}

export interface ConfigField {
  type: 'string' | 'number' | 'integer' | 'boolean' | 'object' | 'array';
  required?: boolean;
  default?: unknown;
  examples?: unknown[];
  enum?: unknown[];
  description?: string;
  dynamic_source?: string;
  [key: string]: unknown;
}

// Instance of a block placed on the canvas
export interface BlockInstance {
  id: string;             // unique node id
  type: string;           // class name, e.g. "RAGBlock"
  config: Record<string, unknown>;
  position: { x: number; y: number };
}

// Connection between blocks
export interface JointConnection {
  id: string;             // unique edge id
  source: string;         // source block id
  sourcePort: string;     // output port name
  target: string;         // target block id
  targetPort: string;     // input port name
  jointType: JointType;
  condition?: string;     // expression for SWITCH/LOOP
  transform?: string;     // optional transform expression
}

// Full topology (what gets exported as YAML)
export interface Topology {
  name: string;
  version: string;
  description: string;
  author: string;
  tags: string[];
  blocks: BlockInstance[];
  joints: JointConnection[];
  settings: Record<string, unknown>;
}

// Response from /api/blocks
export interface BlockCatalogEntry {
  class_name: string;
  metadata: BlockMetadata;
}

// Diagnostics
export type DiagSeverity = 'error' | 'warning' | 'info' | 'ok';

export type DiagFixAction = 'remove_joint' | 'remove_block' | 'focus_config' | 'make_loop';

export interface DiagMessage {
  severity: DiagSeverity;
  message: string;
  blockId?: string;
  jointId?: string;
  suggestion?: string;
  fix?: DiagFixAction;
}

// Blueprint template
export interface BlueprintTemplate {
  id: string;
  name: string;
  description: string;
  icon: string;
  blocks: BlockInstance[];
  joints: JointConnection[];
}

// Terminal / executor output lines
export interface TerminalLine {
  timestamp: number;
  level: 'info' | 'success' | 'error' | 'warn' | 'block';
  blockId?: string;
  message: string;
}

// SSE event from topology execution
export interface ExecutionEvent {
  type: 'block_start' | 'block_end' | 'block_error' | 'joint' | 'log' | 'done';
  blockId?: string;
  data: Record<string, unknown>;
  timestamp: number;
}
