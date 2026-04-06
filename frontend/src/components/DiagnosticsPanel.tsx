import { X, AlertTriangle, AlertCircle, Info, CheckCircle } from 'lucide-react';
import { useStore } from '../store';
import { validateLayout } from '../utils/validator';
import { useEffect } from 'react';
import type { DiagSeverity } from '../types';

const SEVERITY_CONFIG: Record<DiagSeverity, { color: string; icon: typeof AlertCircle; cls: string }> = {
  error: { color: '#ff3333', icon: AlertCircle, cls: 'diag-error' },
  warning: { color: '#ffb000', icon: AlertTriangle, cls: 'diag-warn' },
  info: { color: '#00ffff', icon: Info, cls: 'diag-info' },
  ok: { color: '#00ff41', icon: CheckCircle, cls: 'diag-ok' },
};

export default function DiagnosticsPanel() {
  const {
    showDiagnostics,
    toggleDiagnostics,
    diagnostics,
    setDiagnostics,
    nodes,
    edges,
  } = useStore();

  // Re-run validation whenever nodes/edges change and panel is open
  useEffect(() => {
    if (showDiagnostics) {
      setDiagnostics(validateLayout(nodes, edges));
    }
  }, [showDiagnostics, nodes, edges, setDiagnostics]);

  if (!showDiagnostics) return null;

  const errorCount = diagnostics.filter((d) => d.severity === 'error').length;
  const warnCount = diagnostics.filter((d) => d.severity === 'warning').length;

  return (
    <div className="panel border-t border-terminal-border h-52 flex flex-col">
      {/* Header */}
      <div className="panel-header flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <span>DIAGNOSTICS</span>
          {errorCount > 0 && (
            <span className="text-[10px] diag-error">{errorCount} errors</span>
          )}
          {warnCount > 0 && (
            <span className="text-[10px] diag-warn">{warnCount} warnings</span>
          )}
          {errorCount === 0 && warnCount === 0 && diagnostics.length > 0 && (
            <span className="text-[10px] diag-ok">All good</span>
          )}
        </div>
        <button className="text-terminal-muted hover:text-phosphor" onClick={toggleDiagnostics}>
          <X size={12} />
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-3 py-1 text-xs">
        {diagnostics.length === 0 && (
          <div className="text-terminal-muted italic py-2">
            Add blocks to the canvas to see diagnostics.
          </div>
        )}
        {diagnostics.map((d, i) => {
          const cfg = SEVERITY_CONFIG[d.severity];
          const Icon = cfg.icon;
          return (
            <div
              key={i}
              className="flex items-start gap-2 py-1 hover:bg-terminal-dark/50 border-b border-terminal-border/30"
            >
              <Icon size={12} style={{ color: cfg.color, marginTop: 2 }} className="shrink-0" />
              <div className="flex-1">
                <span className={cfg.cls}>{d.message}</span>
                {d.blockId && (
                  <span className="text-terminal-muted ml-1.5">({d.blockId})</span>
                )}
                {d.suggestion && (
                  <div className="text-phosphor-dim mt-0.5 text-[10px]">
                    💡 {d.suggestion}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
