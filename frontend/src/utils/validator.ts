/* ── Layout Validator / Diagnostics Engine ─────────────────────────────── */
import type { Node, Edge } from '@xyflow/react';
import type { DiagMessage, BlockMetadata } from '../types';

export function validateLayout(nodes: Node[], edges: Edge[]): DiagMessage[] {
  const diags: DiagMessage[] = [];

  if (nodes.length === 0) {
    diags.push({ severity: 'info', message: 'Canvas is empty. Drag blocks from the palette.' });
    return diags;
  }

  /* ── 1. Orphan nodes (no connections) ────────────────────────────── */
  const connected = new Set<string>();
  for (const e of edges) {
    connected.add(e.source);
    connected.add(e.target);
  }
  for (const n of nodes) {
    if (!connected.has(n.id)) {
      diags.push({
        severity: 'warning',
        message: `Orphan block with no connections`,
        blockId: n.id,
        suggestion: 'Connect it to other blocks or remove it.',
      });
    }
  }

  /* ── 2. No input block ───────────────────────────────────────────── */
  const inputBlocks = nodes.filter((n) => (n.data?.meta as BlockMetadata)?.category === 'input');
  if (inputBlocks.length === 0) {
    diags.push({
      severity: 'error',
      message: 'No input block found',
      suggestion: 'Add a CLIInputBlock or WebInputBlock as entry point.',
    });
  }

  /* ── 3. Dead ends (sinks that aren't output blocks) ──────────────── */
  for (const n of nodes) {
    const meta = n.data?.meta as BlockMetadata | undefined;
    if (!meta) continue;
    const hasOutgoing = edges.some((e) => e.source === n.id);
    if (!hasOutgoing && meta.category !== 'output' && connected.has(n.id)) {
      diags.push({
        severity: 'info',
        message: `Block has no outgoing connections`,
        blockId: n.id,
        suggestion: 'This block\'s output goes nowhere. Connect it or mark it as an endpoint.',
      });
    }
  }

  /* ── 4. Cycle detection ──────────────────────────────────────────── */
  const adj = new Map<string, string[]>();
  for (const e of edges) {
    if (!adj.has(e.source)) adj.set(e.source, []);
    adj.get(e.source)!.push(e.target);
  }
  const visited = new Set<string>();
  const recStack = new Set<string>();
  const hasCycle = (node: string): boolean => {
    visited.add(node);
    recStack.add(node);
    for (const neighbor of adj.get(node) ?? []) {
      if (!visited.has(neighbor)) {
        if (hasCycle(neighbor)) return true;
      } else if (recStack.has(neighbor)) {
        // Check if it's a LOOP joint (allowed)
        const edge = edges.find((e) => e.source === node && e.target === neighbor);
        if (edge?.data?.jointType !== 'loop') return true;
      }
    }
    recStack.delete(node);
    return false;
  };
  let cycleFound = false;
  for (const n of nodes) {
    if (!visited.has(n.id)) {
      if (hasCycle(n.id)) {
        cycleFound = true;
        break;
      }
    }
  }
  if (cycleFound) {
    diags.push({
      severity: 'error',
      message: 'Cycle detected in topology (not a LOOP joint)',
      suggestion: 'Remove the cycle or use a LOOP joint type for intentional loops.',
    });
  }

  /* ── 5. Missing required config ──────────────────────────────────── */
  for (const n of nodes) {
    const meta = n.data?.meta as BlockMetadata | undefined;
    const config = (n.data?.config as Record<string, unknown>) ?? {};
    if (!meta) continue;
    for (const [key, field] of Object.entries(meta.config_schema)) {
      if ((field as { required?: boolean }).required && (config[key] === undefined || config[key] === '')) {
        diags.push({
          severity: 'warning',
          message: `Missing required config "${key}"`,
          blockId: n.id,
          suggestion: `Set a value for "${key}" in the config panel.`,
        });
      }
    }
  }

  /* ── 6. Duplicate block IDs ──────────────────────────────────────── */
  const idCounts = new Map<string, number>();
  for (const n of nodes) {
    idCounts.set(n.id, (idCounts.get(n.id) ?? 0) + 1);
  }
  for (const [id, count] of idCounts) {
    if (count > 1) {
      diags.push({
        severity: 'error',
        message: `Duplicate block ID: "${id}" appears ${count} times`,
        blockId: id,
      });
    }
  }

  /* ── 7. All good ─────────────────────────────────────────────────── */
  if (diags.filter((d) => d.severity === 'error' || d.severity === 'warning').length === 0) {
    diags.push({ severity: 'ok', message: 'Topology looks good! Ready to run.' });
  }

  return diags;
}
