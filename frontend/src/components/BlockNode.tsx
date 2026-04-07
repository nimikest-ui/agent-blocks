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

  return (
    <div
      className={`block-node ${selected ? 'selected' : ''}`}
      onContextMenu={handleContextMenu}
      style={{
        borderColor: selected ? meta.color : undefined,
        boxShadow: isRunning
          ? `0 0 12px ${meta.color}80, inset 0 0 8px ${meta.color}20`
          : selected
            ? `0 0 8px ${meta.color}40`
            : undefined,
      }}
    >
      {/* Input handles */}
      {meta.input_ports.map((port, i) => (
        <Handle
          key={`in-${port}`}
          type="target"
          position={Position.Left}
          id={port}
          style={{
            top: `${((i + 1) / (meta.input_ports.length + 1)) * 100}%`,
            background: selected ? meta.color : undefined,
          }}
          title={port}
        />
      ))}

      {/* Header */}
      <div className="block-node-header" style={{ color: meta.color }}>
        <span>{meta.icon}</span>
        <span className="truncate">{meta.name}</span>
        {isRunning && (
          <span className="ml-auto animate-pulse text-amber">●</span>
        )}
      </div>

      {/* Ports preview */}
      <div className="block-node-ports">
        <div className="flex flex-col gap-0.5">
          {meta.input_ports.slice(0, 3).map((p) => (
            <span key={p} className="port-label">← {p}</span>
          ))}
          {meta.input_ports.length > 3 && (
            <span className="text-terminal-muted">+{meta.input_ports.length - 3}</span>
          )}
        </div>
        <div className="flex flex-col gap-0.5 text-right">
          {meta.output_ports.slice(0, 3).map((p) => (
            <span key={p} className="port-label">{p} →</span>
          ))}
          {meta.output_ports.length > 3 && (
            <span className="text-terminal-muted">+{meta.output_ports.length - 3}</span>
          )}
        </div>
      </div>

      {/* Category badge */}
      <div
        className="px-2 py-0.5 text-center text-[9px] uppercase tracking-widest border-t border-terminal-border"
        style={{ color: `${meta.color}99` }}
      >
        {meta.category}
      </div>

      {/* Metrics badge — shown after first execution */}
      {metrics && (
        <div
          className="px-2 py-0.5 text-center text-[9px] border-t border-terminal-border font-mono"
          style={{ color: metrics.success_rate >= 1 ? 'var(--color-phosphor-dim)' : 'var(--color-amber)' }}
          title={`${metrics.calls} call${metrics.calls !== 1 ? 's' : ''}`}
        >
          {metrics.avg_latency_ms}ms · {metrics.success_rate >= 1 ? '✓' : '⚠'}{Math.round(metrics.success_rate * 100)}%
        </div>
      )}

      {/* Output handles */}
      {meta.output_ports.map((port, i) => (
        <Handle
          key={`out-${port}`}
          type="source"
          position={Position.Right}
          id={port}
          style={{
            top: `${((i + 1) / (meta.output_ports.length + 1)) * 100}%`,
            background: selected ? meta.color : undefined,
          }}
          title={port}
        />
      ))}
    </div>
  );
}

export default memo(BlockNode);
