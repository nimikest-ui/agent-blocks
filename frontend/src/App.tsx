import { useEffect } from 'react';
import { ReactFlowProvider } from '@xyflow/react';
import { useStore } from './store';
import { fetchBlocks } from './api';
import TopBar from './components/TopBar';
import BlockPalette from './components/BlockPalette';
import Canvas from './components/Canvas';
import ConfigPanel from './components/ConfigPanel';
import GuidePanel from './components/GuidePanel';
import TerminalOutput from './components/TerminalOutput';
import DiagnosticsPanel from './components/DiagnosticsPanel';
import CRTOverlay from './components/CRTOverlay';

/* ── Fallback catalog for dev (when backend is unavailable) ──────────── */
import { FALLBACK_CATALOG } from './data/fallbackCatalog';

export default function App() {
  const { setCatalog, setBackendConnected, addTerminalLine, selectedNodeId, showTerminal, showDiagnostics, showGuide } = useStore();

  /* ── Load block catalog on mount ─────────────────────────────────── */
  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const catalog = await fetchBlocks();
        if (!cancelled) {
          setCatalog(catalog);
          setBackendConnected(true);
        }
      } catch {
        // Fallback: use hardcoded catalog so the UI works without backend
        if (!cancelled) {
          setCatalog(FALLBACK_CATALOG);
          setBackendConnected(false);
          addTerminalLine({
            timestamp: Date.now(),
            level: 'warn',
            message: 'Backend unavailable — using built-in block catalog.',
          });
        }
      }
    }
    load();
    return () => { cancelled = true; };
  }, []);

  return (
    <ReactFlowProvider>
      <div className="h-full flex flex-col bg-terminal-black">
        {/* Top bar */}
        <TopBar />

        {/* Main area */}
        <div className="flex flex-1 overflow-hidden">
          {/* Left: Block palette */}
          <BlockPalette />

          {/* Center: Canvas + bottom panels */}
          <div className="flex-1 flex flex-col overflow-hidden">
            <Canvas />
            {showTerminal && <TerminalOutput />}
            {showDiagnostics && <DiagnosticsPanel />}
          </div>

          {/* Right: Guide panel or Config panel */}
          {showGuide ? <GuidePanel /> : selectedNodeId ? <ConfigPanel /> : null}
        </div>

        {/* CRT scanline overlay */}
        <CRTOverlay />
      </div>
    </ReactFlowProvider>
  );
}
