import { memo, useCallback } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';
import type { BlockMetadata } from '../types';
import { useStore } from '../store';

interface BlockNodeData {
  blockType: string;
  meta: BlockMetadata;
  config: Record<string, unknown>;
  [key: string]: unknown;
}

function BlockNode({ id, data, selected }: NodeProps) {
  const d = data as unknown as BlockNodeData;
  const meta = d.meta;
  const runningBlockIds = useStore((s) => s.runningBlockIds);
  const removeBlock = useStore((s) => s.removeBlock);
  const blockMetrics = useStore((s) => s.blockMetrics);
  const isRunning = runningBlockIds.has(id);
  const metrics = blockMetrics[id];

  const handleContextMenu = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      if (confirm(`Delete block "${meta.name}"?`)) {
        removeBlock(id);
      }
    },
    [id, meta.name, removeBlock],
  );

  const handleSpread = Math.max(meta.input_ports.length, meta.output_ports.length);
  // Port handles sit in the middle body section; we calculate positions
  // relative to the full node height (accent=4 + header=52 + ports=36*n + footer)
  const topOffset = 56; // px below top where port area starts
  const portRowH = 32; // px per port row

  return (
    <div
      className={`block-node ${selected ? 'selected' : ''} ${isRunning ? 'running' : ''}`}
      onContextMenu={handleContextMenu}
      style={
        {
          '--block-color': meta.color,
          boxShadow: isRunning
            ? `0 0 18px ${meta.color}60, 0 4px 24px ${meta.color}20`
            : selected
              ? `0 0 0 2px ${meta.color}, 0 4px 20px ${meta.color}30`
              : undefined,
        } as React.CSSProperties
      }
    >
      {/* Colored top accent bar */}
      <div className="block-node-accent" style={{ background: meta.color }} />

      {/* Input port handles — left side */}
      {meta.input_ports.map((port, i) => (
        <Handle
          key={`in-${port}`}
          type="target"
          position={Position.Left}
          id={port}
          style={{
            top: topOffset + portRowH * i + portRowH / 2,
            left: -6,
            background: '#1a1a1a',
            border: `2px solid ${meta.color}`,
            width: 12,
            height: 12,
            borderRadius: 3,
          }}
        />
      ))}

      {/* Header */}
      <div className="block-node-header">
        <span className="block-node-icon" style={{ color: meta.color }}>
          {meta.icon}
        </span>
        <div className="block-node-title">
          <span className="block-node-name">{meta.name}</span>
          <span className="block-node-id" style={{ color: `${meta.color}88` }}>
            {id}
          </span>
        </div>
        {isRunning && (
          <span className="block-node-running-dot" />
        )}
      </div>

      {/* Category + metrics row */}
      <div className="block-node-meta">
        <span className="block-node-category" style={{ borderColor: `${meta.color}55`, color: `${meta.color}cc` }}>
          {meta.category}
        </span>
        {metrics && (
          <span
            className="block-node-metrics"
            style={{ color: metrics.success_rate >= 1 ? '#5a5' : 'var(--color-amber)' }}
            title={`${metrics.calls} call${metrics.calls !== 1 ? 's' : ''}`}
          >
            {metrics.avg_latency_ms}ms&nbsp;·&nbsp;{metrics.success_rate >= 1 ? '✓' : '⚠'}&thinsp;{Math.round(metrics.success_rate * 100)}%
          </span>
        )}
      </div>

      {/* Port rows */}
      {Array.from({ length: handleSpread }).map((_, i) => {
        const inPort = meta.input_ports[i];
        const outPort = meta.output_ports[i];
        return (
          <div key={i} className="block-node-port-row">
            <span className="block-node-port in" style={{ opacity: inPort ? 1 : 0 }}>
              {inPort ?? ''}
            </span>
            <span className="block-node-port-divider">→</span>
            <span className="block-node-port out" style={{ color: meta.color, opacity: outPort ? 1 : 0 }}>
              {outPort ?? ''}
            </span>
          </div>
        );
      })}

      {/* Output port handles — right side */}
      {meta.output_ports.map((port, i) => (
        <Handle
          key={`out-${port}`}
          type="source"
          position={Position.Right}
          id={port}
          style={{
            top: topOffset + portRowH * i + portRowH / 2,
            right: -6,
            background: meta.color,
            border: `2px solid ${meta.color}`,
            width: 12,
            height: 12,
            borderRadius: 3,
          }}
        />
      ))}
    </div>
  );
}

export default memo(BlockNode);
