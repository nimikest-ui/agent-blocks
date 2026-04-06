import { X, Trash2, Copy } from 'lucide-react';
import { useStore } from '../store';
import type { BlockMetadata, ConfigField, JointType } from '../types';
import { useCallback } from 'react';

const JOINT_TYPES: JointType[] = ['pipe', 'fork', 'switch', 'loop', 'buffer', 'broadcast'];

export default function ConfigPanel() {
  const {
    selectedNodeId,
    setSelectedNodeId,
    nodes,
    edges,
    updateBlockConfig,
    removeBlock,
    addBlock,
    setEdgeJointType,
  } = useStore();

  const node = nodes.find((n) => n.id === selectedNodeId);
  if (!node) return null;

  const meta = node.data.meta as BlockMetadata;
  const config = (node.data.config as Record<string, unknown>) ?? {};
  const blockType = node.data.blockType as string;

  const connectedEdges = edges.filter(
    (e) => e.source === node.id || e.target === node.id,
  );

  const handleConfigChange = useCallback(
    (key: string, value: unknown) => {
      updateBlockConfig(node.id, { ...config, [key]: value });
    },
    [node.id, config, updateBlockConfig],
  );

  const handleDuplicate = useCallback(() => {
    addBlock(blockType, {
      x: node.position.x + 40,
      y: node.position.y + 40,
    });
  }, [blockType, node.position, addBlock]);

  const handleDelete = useCallback(() => {
    removeBlock(node.id);
  }, [node.id, removeBlock]);

  return (
    <div className="panel w-72 flex flex-col border-l border-terminal-border overflow-hidden">
      {/* Header */}
      <div className="panel-header flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-base">{meta.icon}</span>
          <span className="truncate text-sm font-bold" style={{ color: meta.color }}>
            {meta.name}
          </span>
        </div>
        <button
          className="text-terminal-muted hover:text-phosphor"
          onClick={() => setSelectedNodeId(null)}
        >
          <X size={16} />
        </button>
      </div>

      {/* Info */}
      <div className="px-4 py-2.5 border-b" style={{ borderColor: '#222' }}>
        <div className="text-xs uppercase tracking-wider mb-1" style={{ color: '#999' }}>
          {meta.category} • {blockType}
        </div>
        <div className="text-[13px] leading-snug" style={{ color: '#bbb' }}>
          {meta.description}
        </div>
      </div>

      {/* ID */}
      <div className="px-4 py-2 border-b flex items-center gap-2" style={{ borderColor: '#222' }}>
        <span className="text-xs" style={{ color: '#888' }}>ID:</span>
        <code className="text-xs text-phosphor">{node.id}</code>
      </div>

      {/* Config fields */}
      <div className="flex-1 overflow-y-auto">
        <div className="px-4 py-3 border-b border-terminal-border">
          <div className="text-xs uppercase tracking-wider mb-2 font-semibold" style={{ color: '#999' }}>
            Configuration
          </div>
          {Object.keys(meta.config_schema).length === 0 ? (
            <div className="text-[13px] italic" style={{ color: '#555' }}>No config options</div>
          ) : (
            <div className="flex flex-col gap-3">
              {Object.entries(meta.config_schema).map(([key, field]) => (
                <ConfigFieldInput
                  key={key}
                  fieldKey={key}
                  field={field as ConfigField}
                  value={config[key]}
                  onChange={(v) => handleConfigChange(key, v)}
                />
              ))}
            </div>
          )}
        </div>

        {/* Connected joints */}
        {connectedEdges.length > 0 && (
          <div className="px-4 py-3 border-b border-terminal-border">
            <div className="text-xs uppercase tracking-wider mb-2 font-semibold" style={{ color: '#999' }}>
              Joints ({connectedEdges.length})
            </div>
            <div className="flex flex-col gap-2">
              {connectedEdges.map((edge) => {
                const isSource = edge.source === node.id;
                const otherNode = nodes.find(
                  (n) => n.id === (isSource ? edge.target : edge.source),
                );
                const jt = (edge.data?.jointType as JointType) ?? 'pipe';
                return (
                  <div key={edge.id} className="flex items-center gap-2 text-[13px]">
                    <span className="text-terminal-muted">
                      {isSource ? '→' : '←'}
                    </span>
                    <span className="truncate flex-1 text-phosphor-dim">
                      {(otherNode?.data?.meta as BlockMetadata)?.name ?? '?'}
                    </span>
                    <select
                      className="text-xs py-0.5 px-1.5"
                      value={jt}
                      onChange={(e) =>
                        setEdgeJointType(edge.id, e.target.value as JointType)
                      }
                    >
                      {JOINT_TYPES.map((t) => (
                        <option key={t} value={t}>
                          {t.toUpperCase()}
                        </option>
                      ))}
                    </select>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Ports */}
        <div className="px-4 py-3">
          <div className="text-xs uppercase tracking-wider mb-1.5 font-semibold" style={{ color: '#999' }}>
            Ports
          </div>
          <div className="grid grid-cols-2 gap-1.5 text-[13px]">
            <div>
              <div className="mb-0.5 font-semibold" style={{ color: '#666' }}>IN</div>
              {meta.input_ports.map((p) => (
                <div key={p} className="text-phosphor-dim">← {p}</div>
              ))}
            </div>
            <div className="text-right">
              <div className="mb-0.5 font-semibold" style={{ color: '#666' }}>OUT</div>
              {meta.output_ports.map((p) => (
                <div key={p} className="text-phosphor-dim">{p} →</div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Actions */}
      <div className="p-3 border-t border-terminal-border flex gap-2">
        <button className="btn flex-1 flex items-center justify-center gap-1.5" onClick={handleDuplicate}>
          <Copy size={13} /> Clone
        </button>
        <button className="btn btn-danger flex-1 flex items-center justify-center gap-1.5" onClick={handleDelete}>
          <Trash2 size={13} /> Delete
        </button>
      </div>
    </div>
  );
}

/* ── Single config field renderer ──────────────────────────────────────── */
function ConfigFieldInput({
  fieldKey,
  field,
  value,
  onChange,
}: {
  fieldKey: string;
  field: ConfigField;
  value: unknown;
  onChange: (v: unknown) => void;
}) {
  const displayValue = value ?? field.default ?? '';

  if (field.enum && field.enum.length > 0) {
    return (
      <label className="flex flex-col gap-0.5">
        <span className="text-[13px]" style={{ color: '#bbb' }}>
          {fieldKey}
          {field.required && <span className="text-red-alert ml-0.5">*</span>}
        </span>
        <select
          className="text-[13px]"
          value={String(displayValue)}
          onChange={(e) => onChange(e.target.value)}
        >
          {field.enum.map((v) => (
            <option key={String(v)} value={String(v)}>
              {String(v)}
            </option>
          ))}
        </select>
      </label>
    );
  }

  if (field.type === 'boolean') {
    return (
      <label className="flex items-center gap-2 text-[13px]">
        <input
          type="checkbox"
          checked={!!displayValue}
          onChange={(e) => onChange(e.target.checked)}
          className="accent-phosphor w-4 h-4"
        />
        <span className="text-[13px]" style={{ color: '#bbb' }}>
          {fieldKey}
        </span>
      </label>
    );
  }

  if (field.type === 'number' || field.type === 'integer') {
    return (
      <label className="flex flex-col gap-0.5">
        <span className="text-[13px]" style={{ color: '#bbb' }}>
          {fieldKey}
          {field.required && <span className="text-red-alert ml-0.5">*</span>}
        </span>
        <input
          type="number"
          step={field.type === 'integer' ? 1 : 'any'}
          value={String(displayValue)}
          onChange={(e) =>
            onChange(field.type === 'integer' ? parseInt(e.target.value) : parseFloat(e.target.value))
          }
          className="text-[13px]"
          placeholder={field.description}
        />
      </label>
    );
  }

  // Default: string
  return (
    <label className="flex flex-col gap-0.5">
      <span className="text-[13px]" style={{ color: '#bbb' }}>
        {fieldKey}
        {field.required && <span className="text-red-alert ml-0.5">*</span>}
      </span>
      <input
        type="text"
        value={String(displayValue)}
        onChange={(e) => onChange(e.target.value)}
        className="text-[13px]"
        placeholder={field.description ?? field.examples?.[0]?.toString()}
      />
    </label>
  );
}
