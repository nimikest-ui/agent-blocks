import { X, AlertTriangle, AlertCircle, Info, CheckCircle, RefreshCw, Wrench } from 'lucide-react';
import { useStore } from '../store';
import { validateTopology } from '../api';
import { useEffect, useState, useCallback, useRef } from 'react';
import type { DiagSeverity } from '../types';

const SEVERITY_CONFIG: Record<DiagSeverity, { color: string; icon: typeof AlertCircle; cls: string }> = {
  error: { color: '#ff3333', icon: AlertCircle, cls: 'diag-error' },
  warning: { color: '#ffb000', icon: AlertTriangle, cls: 'diag-warn' },
  info: { color: '#00ffff', icon: Info, cls: 'diag-info' },
  ok: { color: '#00ff41', icon: CheckCircle, cls: 'diag-ok' },
};

const FIX_LABELS: Record<string, string> = {
  remove_joint: 'Remove pipe',
  remove_block: 'Remove block',
  focus_config: 'Edit config',
  make_loop: 'Make LOOP',
};

export default function DiagnosticsPanel() {
  const {
    showDiagnostics,
    toggleDiagnostics,
    diagnostics,
    setDiagnostics,
    nodes,
    edges,
    exportTopology,
    focusBlock,
    focusJoint,
    applyDiagFix,
  } = useStore();

  const [validating, setValidating] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const runValidation = useCallback(async () => {
    setValidating(true);
    try {
      const topo = exportTopology();
      const results = await validateTopology(topo as any);
      setDiagnostics(results);
    } catch {
      setDiagnostics([{ severity: 'warning', message: 'Backend offline — validation unavailable' }]);
    } finally {
      setValidating(false);
    }
  }, [exportTopology, setDiagnostics]);

  // Debounced re-validation whenever nodes/edges change and panel is open
  useEffect(() => {
    if (!showDiagnostics) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(runValidation, 500);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [showDiagnostics, nodes, edges, runValidation]);

  if (!showDiagnostics) return null;

  const errorCount = diagnostics.filter((d) => d.severity === 'error').length;
  const warnCount = diagnostics.filter((d) => d.severity === 'warning').length;
  const fixableCount = diagnostics.filter((d) => d.fix).length;

  const handleAutoFixAll = () => {
    const fixable = diagnostics.filter((d) => d.fix);
    for (const d of fixable) applyDiagFix(d);
    // Re-validate after fixes
    setTimeout(runValidation, 100);
  };

  const handleNavigate = (d: typeof diagnostics[number]) => {
    if (d.jointId) {
      focusJoint(d.jointId);
    } else if (d.blockId) {
      focusBlock(d.blockId);
    }
  };

  return (
    <div className="panel border-t border-terminal-border h-52 flex flex-col">
      {/* Header */}
      <div className="panel-header flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <span>DIAGNOSTICS</span>
          {validating && (
            <span className="text-[10px] text-terminal-muted flex items-center gap-1">
              <RefreshCw size={9} className="animate-spin" />
              Checking...
            </span>
          )}
          {!validating && errorCount > 0 && (
            <span className="text-[10px] diag-error">{errorCount} errors</span>
          )}
          {!validating && warnCount > 0 && (
            <span className="text-[10px] diag-warn">{warnCount} warnings</span>
          )}
          {!validating && errorCount === 0 && warnCount === 0 && diagnostics.length > 0 && (
            <span className="text-[10px] diag-ok">All good</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {fixableCount > 0 && (
            <button
              className="flex items-center gap-1 text-[10px] px-2 py-0.5 rounded border border-amber/40 text-amber hover:bg-amber/10 transition-colors"
              title={`Auto-fix ${fixableCount} issue${fixableCount > 1 ? 's' : ''}`}
              onClick={handleAutoFixAll}
            >
              <Wrench size={10} />
              Fix all ({fixableCount})
            </button>
          )}
          <button
            className="text-terminal-muted hover:text-phosphor"
            title="Re-check"
            onClick={runValidation}
          >
            <RefreshCw size={11} />
          </button>
          <button className="text-terminal-muted hover:text-phosphor" onClick={toggleDiagnostics}>
            <X size={12} />
          </button>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-3 py-1 text-xs">
        {diagnostics.length === 0 && !validating && (
          <div className="text-terminal-muted italic py-2">
            Add blocks to the canvas to see diagnostics.
          </div>
        )}
        {diagnostics.map((d, i) => {
          const cfg = SEVERITY_CONFIG[d.severity];
          const Icon = cfg.icon;
          const isClickable = !!(d.blockId || d.jointId);
          return (
            <div
              key={i}
              role={isClickable ? 'button' : undefined}
              tabIndex={isClickable ? 0 : undefined}
              onClick={isClickable ? () => handleNavigate(d) : undefined}
              onKeyDown={isClickable ? (e) => e.key === 'Enter' && handleNavigate(d) : undefined}
              title={isClickable ? (d.jointId ? `Click to highlight pipe: ${d.jointId}` : `Click to jump to block: ${d.blockId}`) : undefined}
              className={`flex items-start gap-2 py-1.5 border-b border-terminal-border/30 ${
                isClickable
                  ? 'cursor-pointer hover:bg-terminal-dark/70 active:opacity-70'
                  : 'hover:bg-terminal-dark/50'
              }`}
            >
              <Icon size={12} style={{ color: cfg.color, marginTop: 2 }} className="shrink-0" />
              <div className="flex-1 min-w-0">
                <span className={cfg.cls}>{d.message}</span>
                {d.jointId && (
                  <span
                    className="ml-1.5 text-[10px] font-mono underline underline-offset-2"
                    style={{ color: '#ff3333', opacity: 0.9 }}
                  >
                    ⚡ pipe
                  </span>
                )}
                {d.blockId && !d.jointId && (
                  <span
                    className="ml-1.5 text-[10px] font-mono underline underline-offset-2"
                    style={{ color: cfg.color, opacity: 0.8 }}
                  >
                    → {d.blockId}
                  </span>
                )}
                {d.suggestion && (
                  <div className="text-phosphor-dim mt-0.5 text-[10px]">
                    💡 {d.suggestion}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-1 shrink-0">
                {d.fix && (
                  <button
                    className="text-[9px] px-1.5 py-0.5 rounded border border-terminal-border hover:border-amber hover:text-amber transition-colors"
                    title={FIX_LABELS[d.fix] ?? 'Fix'}
                    onClick={(e) => { e.stopPropagation(); applyDiagFix(d); setTimeout(runValidation, 100); }}
                  >
                    <Wrench size={9} className="inline mr-0.5" />
                    {FIX_LABELS[d.fix] ?? 'Fix'}
                  </button>
                )}
                {isClickable && (
                  <span className="text-terminal-muted mt-0.5" style={{ fontSize: 9 }}>⌖</span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
