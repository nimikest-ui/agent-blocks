import { useCallback, useEffect, useRef, useState } from 'react';
import * as yaml from 'js-yaml';
import {
  Play,
  Square,
  Save,
  Trash2,
  Download,
  Upload,
  Ghost,
  Dices,
  Stethoscope,
  Terminal,
  Layers,
  Wifi,
  WifiOff,
  BookOpen,
} from 'lucide-react';
import { useStore } from '../store';
import { saveTopology, runTopology } from '../api';
import { generateRandomTopology } from '../utils/randomTopology';
import { BLUEPRINTS } from '../data/templates';
import MidiRadio from './MidiRadio';

/* ── Tiny LED dot component ────────────────────────────────────────── */
function Led({ state }: { state: 'off' | 'on' | 'red' | 'amber' }) {
  return <span className={`led led-${state}`} />;
}

/* ── Flash helper: returns class for N ms ──────────────────────────── */
function useFlash(duration = 600) {
  const [cls, setCls] = useState('');
  const fire = useCallback(
    (className: string) => {
      setCls(className);
      setTimeout(() => setCls(''), duration);
    },
    [duration],
  );
  return [cls, fire] as const;
}

export default function TopBar() {
  const {
    exportTopology,
    loadTopology,
    clearCanvas,
    toggleDiagnostics,
    showDiagnostics,
    toggleTerminal,
    showTerminal,
    activeBlueprint,
    setActiveBlueprint,
    addTerminalLine,
    setRunningBlock,
    setBlockMetrics,
    clearBlockMetrics,
    catalog,
    nodes,
    backendConnected,
    runningBlockIds,
    showGuide,
    toggleGuide,
  } = useStore();

  const [topoName, setTopoName] = useState('untitled');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<(() => void) | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [runError, setRunError] = useState(false);

  /* per-button flash states */
  const [saveFlash, fireSave] = useFlash(1200);
  const [importFlash, fireImport] = useFlash(1200);
  const [yamlFlash, fireYaml] = useFlash(800);
  const [chaosFlash, fireChaos] = useFlash(800);

  /* clear run-error blink after a few seconds */
  useEffect(() => {
    if (!runError) return;
    const t = setTimeout(() => setRunError(false), 4000);
    return () => clearTimeout(t);
  }, [runError]);

  /* ── Save ─────────────────────────────────────────────────────────── */
  const handleSave = useCallback(async () => {
    try {
      const topo = exportTopology(topoName);
      await saveTopology(topo);
      fireSave('btn-flash-ok');
      addTerminalLine({ timestamp: Date.now(), level: 'success', message: `Topology "${topoName}" saved.` });
    } catch (e) {
      fireSave('btn-error-blink');
      addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Save failed: ${e}` });
    }
  }, [topoName, exportTopology, addTerminalLine, fireSave]);

  /* ── Export YAML ─────────────────────────────────────────────────── */
  const handleExportYAML = useCallback(() => {
    const topo = exportTopology(topoName);
    const yamlStr = yaml.dump(topo, { lineWidth: 120 });
    const blob = new Blob([yamlStr], { type: 'text/yaml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${topoName}.yaml`;
    a.click();
    URL.revokeObjectURL(url);
    fireYaml('btn-flash-ok');
  }, [topoName, exportTopology, fireYaml]);

  /* ── Import YAML ─────────────────────────────────────────────────── */
  const handleImportYAML = useCallback(() => {
    fileInputRef.current?.click();
  }, []);

  const handleFileChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const raw = yaml.load(reader.result as string) as Record<string, unknown>;
          const topoData = (raw.topology as Record<string, unknown>) ?? raw;

          let blocks = topoData.blocks as Array<Record<string, unknown>> | Record<string, Record<string, unknown>>;
          let blockList: Array<Record<string, unknown>>;
          if (Array.isArray(blocks)) {
            blockList = blocks;
          } else {
            blockList = Object.entries(blocks).map(([id, b]) => ({ id, ...b }));
          }

          const jointsRaw = (topoData.joints ?? topoData.connections ?? []) as Array<Record<string, unknown>>;
          const joints = jointsRaw.map((j, i) => {
            if (j.from && j.to) {
              const [src, srcPort] = (j.from as string).split('.');
              const [tgt, tgtPort] = (j.to as string).split('.');
              return {
                id: `e-import-${i}`,
                source: src,
                sourcePort: srcPort ?? 'output',
                target: tgt,
                targetPort: tgtPort ?? 'input',
                jointType: ((j.type as string) ?? 'pipe').toLowerCase(),
              };
            }
            return j;
          });

          const topo = {
            name: (topoData.name as string) ?? file.name.replace('.yaml', ''),
            version: (topoData.version as string) ?? '1.0.0',
            description: (topoData.description as string) ?? '',
            author: (topoData.author as string) ?? 'imported',
            tags: (topoData.tags as string[]) ?? [],
            blocks: blockList.map((b, i) => ({
              id: (b.id as string) ?? `block_${i}`,
              type: (b.type as string) ?? 'unknown',
              config: (b.config as Record<string, unknown>) ?? {},
              position: (b.position as { x: number; y: number }) ?? {
                x: 100 + (i % 4) * 250,
                y: 80 + Math.floor(i / 4) * 200,
              },
            })),
            joints,
            settings: (topoData.settings as Record<string, unknown>) ?? {},
          };

          setTopoName(topo.name);
          loadTopology(topo as any);
          fireImport('btn-flash-ok');
          addTerminalLine({ timestamp: Date.now(), level: 'success', message: `Imported "${topo.name}" (${topo.blocks.length} blocks, ${topo.joints.length} joints)` });
        } catch (err) {
          fireImport('btn-error-blink');
          addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Import failed: ${err}` });
        }
      };
      reader.readAsText(file);
      e.target.value = '';
    },
    [loadTopology, addTerminalLine, fireImport],
  );

  /* ── Run ──────────────────────────────────────────────────────────── */
  const handleRun = useCallback(() => {
    if (abortRef.current) {
      abortRef.current();
      abortRef.current = null;
      setIsRunning(false);
      addTerminalLine({ timestamp: Date.now(), level: 'warn', message: 'Execution aborted.' });
      return;
    }
    const topo = exportTopology(topoName);
    if (topo.blocks.length === 0) {
      setRunError(true);
      addTerminalLine({ timestamp: Date.now(), level: 'warn', message: 'Nothing to run — canvas is empty.' });
      return;
    }
    setIsRunning(true);
    setRunError(false);
    clearBlockMetrics();
    addTerminalLine({ timestamp: Date.now(), level: 'info', message: `▶ Running topology "${topoName}"...` });
    if (!showTerminal) toggleTerminal();

    abortRef.current = runTopology(
      topo,
      (evt) => {
        if (evt.type === 'block_start') {
          setRunningBlock(evt.data.blockId as string, true);
          addTerminalLine({ timestamp: Date.now(), level: 'block', blockId: evt.data.blockId as string, message: `⏳ ${evt.data.blockId} started` });
        } else if (evt.type === 'block_end') {
          setRunningBlock(evt.data.blockId as string, false);
          const m = evt.data.metrics as { avg_latency_ms: number; success_rate: number; calls: number } | undefined;
          if (m) setBlockMetrics(evt.data.blockId as string, m);
          addTerminalLine({ timestamp: Date.now(), level: 'success', blockId: evt.data.blockId as string, message: `✓ ${evt.data.blockId} done · ${m ? `${m.avg_latency_ms}ms · ${Math.round(m.success_rate * 100)}%` : ''}` });
        } else if (evt.type === 'block_error') {
          setRunningBlock(evt.data.blockId as string, false);
          addTerminalLine({ timestamp: Date.now(), level: 'error', blockId: evt.data.blockId as string, message: `✗ ${evt.data.blockId}: ${evt.data.error}` });
        } else if (evt.type === 'log') {
          addTerminalLine({ timestamp: Date.now(), level: 'info', message: evt.data.message as string });
        }
      },
      () => {
        abortRef.current = null;
        setIsRunning(false);
        addTerminalLine({ timestamp: Date.now(), level: 'success', message: '✓ Execution complete.' });
      },
      (err) => {
        abortRef.current = null;
        setIsRunning(false);
        setRunError(true);
        addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Execution error: ${err}` });
      },
    );
  }, [topoName, exportTopology, showTerminal, toggleTerminal, addTerminalLine, setRunningBlock, setBlockMetrics, clearBlockMetrics]);

  /* ── Derived states ──────────────────────────────────────────────── */
  const hasBlocks = nodes.length > 0;
  const isExecuting = runningBlockIds.size > 0;

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 border-b border-terminal-border bg-terminal-panel select-none">
      {/* Logo */}
      <span className="glow-text text-sm font-bold tracking-wider mr-2">
        🧱 AGENT BLOCKS
      </span>

      {/* Backend status LED */}
      <span
        className="flex items-center gap-1 text-[10px] mr-1"
        title={backendConnected ? 'Backend connected' : 'Backend offline — using fallback catalog'}
        style={{ color: backendConnected ? 'var(--color-phosphor-dim)' : 'var(--color-amber)' }}
      >
        {backendConnected ? <Wifi size={10} /> : <WifiOff size={10} />}
        <Led state={backendConnected ? 'on' : 'amber'} />
      </span>

      <div className="w-px h-5 bg-terminal-border" />

      {/* Topology name */}
      <input
        className="w-36 text-xs"
        value={topoName}
        onChange={(e) => setTopoName(e.target.value)}
        placeholder="topology name"
      />
      <div className="w-px h-5 bg-terminal-border" />

      {/* ── Action buttons ─────────────────────────────────────────── */}
      <button
        className={`btn flex items-center gap-1 ${
          isRunning ? 'btn-active' : runError ? 'btn-error-blink' : ''
        }`}
        onClick={handleRun}
        title={isRunning ? 'Stop execution' : 'Run topology'}
      >
        <Led state={isRunning ? 'on' : runError ? 'red' : 'off'} />
        {isRunning ? <Square size={12} /> : <Play size={12} />}
        {isRunning ? 'STOP' : 'RUN'}
      </button>

      <button
        className={`btn flex items-center gap-1 ${
          !backendConnected ? 'btn-warn-blink' : saveFlash
        }`}
        onClick={handleSave}
        title={backendConnected ? 'Save to server' : 'Backend offline — save unavailable'}
      >
        <Led state={!backendConnected ? 'amber' : saveFlash === 'btn-flash-ok' ? 'on' : saveFlash === 'btn-error-blink' ? 'red' : 'off'} />
        <Save size={12} /> SAVE
      </button>

      <button
        className={`btn flex items-center gap-1 ${yamlFlash}`}
        onClick={handleExportYAML}
        title="Export as YAML"
      >
        <Led state={yamlFlash === 'btn-flash-ok' ? 'on' : 'off'} />
        <Download size={12} /> YAML
      </button>

      <button
        className={`btn flex items-center gap-1 ${importFlash}`}
        onClick={handleImportYAML}
        title="Import YAML"
      >
        <Led state={importFlash === 'btn-flash-ok' ? 'on' : importFlash === 'btn-error-blink' ? 'red' : 'off'} />
        <Upload size={12} /> IMPORT
      </button>
      <input ref={fileInputRef} type="file" accept=".yaml,.yml" className="hidden" onChange={handleFileChange} />

      <button className="btn btn-danger flex items-center gap-1" onClick={clearCanvas} title="Clear canvas">
        <Led state={hasBlocks ? 'off' : 'off'} />
        <Trash2 size={12} /> CLEAR
      </button>

      <div className="flex-1" />

      {/* ── Toggle buttons ─────────────────────────────────────────── */}
      <button        className={`btn flex items-center gap-1 ${showGuide ? 'btn-active' : ''}`}
        onClick={toggleGuide}
        title="Agent builder guide"
      >
        <Led state={showGuide ? 'on' : 'off'} />
        <BookOpen size={12} /> GUIDE
      </button>

      <button        className={`btn flex items-center gap-1 ${activeBlueprint ? 'btn-active' : ''}`}
        onClick={() => {
          if (activeBlueprint) {
            setActiveBlueprint(null);
          } else {
            const idx = Math.floor(Math.random() * BLUEPRINTS.length);
            setActiveBlueprint(BLUEPRINTS[idx]);
            addTerminalLine({ timestamp: Date.now(), level: 'info', message: `Blueprint: ${BLUEPRINTS[idx].name}` });
          }
        }}
        title="Blueprint mode — ghost overlay showing block placement"
      >
        <Led state={activeBlueprint ? 'on' : 'off'} />
        <Ghost size={12} /> GHOST
      </button>

      <button
        className={`btn flex items-center gap-1 ${chaosFlash}`}
        onClick={() => {
          const topo = generateRandomTopology(catalog);
          loadTopology(topo);
          setTopoName(topo.name);
          fireChaos('btn-flash-ok');
          addTerminalLine({ timestamp: Date.now(), level: 'info', message: `🎲 Chaos mode: "${topo.name}" (${topo.blocks.length} blocks, ${topo.joints.length} joints)` });
        }}
        title="Random topology — Chaos Mode"
      >
        <Led state={chaosFlash === 'btn-flash-ok' ? 'on' : 'off'} />
        <Dices size={12} /> CHAOS
      </button>

      <button
        className={`btn flex items-center gap-1 ${showDiagnostics ? 'btn-active' : ''}`}
        onClick={toggleDiagnostics}
        title="Diagnostics"
      >
        <Led state={showDiagnostics ? 'on' : 'off'} />
        <Stethoscope size={12} /> DIAG
      </button>

      <button
        className={`btn flex items-center gap-1 ${showTerminal ? 'btn-active' : ''}`}
        onClick={toggleTerminal}
        title="Terminal output"
      >
        <Led state={showTerminal ? 'on' : 'off'} />
        <Terminal size={12} /> TERM
      </button>

      {/* MIDI Radio */}
      <MidiRadio />

      {/* Block count */}
      <div className="flex items-center gap-1 text-xs text-terminal-muted">
        <Layers size={11} />
        {nodes.length}
        {isExecuting && (
          <span className="led led-on" style={{ marginLeft: 4 }} title="Blocks executing" />
        )}
      </div>
    </div>
  );
}
