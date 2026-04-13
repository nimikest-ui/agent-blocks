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
import { saveTopology, runTopologyInTerminal, listTopologies, loadTopology as fetchTopology, validateTopology } from '../api';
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
    setDiagnostics,
    toggleTerminal,
    showTerminal,
    activeBlueprint,
    setActiveBlueprint,
    addTerminalLine,
    catalog,
    nodes,
    backendConnected,
    runningBlockIds,
    showGuide,
    toggleGuide,
  } = useStore();

  const [topoName, setTopoName] = useState('untitled');
  const [savedTopos, setSavedTopos] = useState<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  /* fetch saved topology names from backend */
  useEffect(() => {
    listTopologies().then(setSavedTopos).catch(() => {});
  }, [backendConnected]);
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
  const handleRun = useCallback(async () => {
    if (isRunning) {
      setIsRunning(false);
      addTerminalLine({ timestamp: Date.now(), level: 'warn', message: 'Stopped.' });
      return;
    }
    const topo = exportTopology(topoName);
    if (topo.blocks.length === 0) {
      setRunError(true);
      addTerminalLine({ timestamp: Date.now(), level: 'warn', message: 'Nothing to run — canvas is empty.' });
      return;
    }

    // Preflight validation
    try {
      const results = await validateTopology(topo as any);
      const errors = results.filter((d) => d.severity === 'error');
      if (errors.length > 0) {
        setDiagnostics(results);
        if (!showDiagnostics) toggleDiagnostics();
        addTerminalLine({
          timestamp: Date.now(),
          level: 'error',
          message: `[PREFLIGHT] ${errors.length} error(s) — fix before running`,
        });
        setRunError(true);
        return;
      }
      const warnings = results.filter((d) => d.severity === 'warning');
      if (warnings.length > 0) {
        addTerminalLine({
          timestamp: Date.now(),
          level: 'warn',
          message: `[PREFLIGHT] ${warnings.length} warning(s) — proceeding anyway`,
        });
      }
    } catch {
      // Backend offline — proceed without preflight
    }

    setIsRunning(true);
    setRunError(false);
    addTerminalLine({ timestamp: Date.now(), level: 'info', message: `▶ Launching "${topoName}" in terminal...` });
    if (!showTerminal) toggleTerminal();

    try {
      const result = await runTopologyInTerminal(topo);
      if (result.ok) {
        addTerminalLine({ timestamp: Date.now(), level: 'success', message: `✓ Topology started (PID ${result.pid}). Log: ${result.log}` });
        // Open ChatWebUI tab if present — wait for Flask to start
        const webUiBlock = topo.blocks.find((b: { type: string }) => b.type === 'ChatWebUIBlock');
        if (webUiBlock) {
          const port = (webUiBlock.config as { port?: number })?.port ?? 7860;
          addTerminalLine({ timestamp: Date.now(), level: 'info', message: `⏳ Opening http://localhost:${port} in 3s...` });
          setTimeout(() => window.open(`http://localhost:${port}`, '_blank'), 3000);
        }
      } else {
        setRunError(true);
        addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Launch failed: ${result.error}` });
      }
    } catch (e) {
      setRunError(true);
      addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Launch error: ${e}` });
    } finally {
      setIsRunning(false);
    }
  }, [topoName, exportTopology, isRunning, showTerminal, toggleTerminal, addTerminalLine]);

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

      {/* Load saved topology */}
      {savedTopos.length > 0 && (
        <select
          className="text-xs bg-terminal-bg border border-terminal-border text-terminal-text px-1 py-0.5 rounded cursor-pointer"
          value=""
          title="Load saved topology"
          onChange={async (e) => {
            const name = e.target.value;
            if (!name) return;
            try {
              const topo = await fetchTopology(name);
              setTopoName(topo.name ?? name);
              loadTopology(topo as any);
              addTerminalLine({ timestamp: Date.now(), level: 'success', message: `Loaded "${name}"` });
            } catch (err) {
              addTerminalLine({ timestamp: Date.now(), level: 'error', message: `Load failed: ${err}` });
            }
          }}
        >
          <option value="">📂 load…</option>
          {savedTopos.map((n) => (
            <option key={n} value={n}>{n}</option>
          ))}
        </select>
      )}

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
