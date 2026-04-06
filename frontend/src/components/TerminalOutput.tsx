import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { useStore } from '../store';

const LEVEL_COLORS: Record<string, string> = {
  info: '#00ff41',
  success: '#00ff41',
  error: '#ff3333',
  warn: '#ffb000',
  block: '#00ffff',
};

const LEVEL_PREFIX: Record<string, string> = {
  info: '[INFO]',
  success: '[ OK ]',
  error: '[ERR!]',
  warn: '[WARN]',
  block: '[BLCK]',
};

export default function TerminalOutput() {
  const { terminalLines, clearTerminal, showTerminal, toggleTerminal } = useStore();
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [terminalLines.length]);

  if (!showTerminal) return null;

  return (
    <div className="panel border-t border-terminal-border h-48 flex flex-col">
      {/* Header */}
      <div className="panel-header flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <span>TERMINAL</span>
          <span className="text-terminal-muted text-[10px]">{terminalLines.length} lines</span>
        </div>
        <div className="flex items-center gap-2">
          <button className="text-terminal-muted hover:text-phosphor text-[10px]" onClick={clearTerminal}>
            CLEAR
          </button>
          <button className="text-terminal-muted hover:text-phosphor" onClick={toggleTerminal}>
            <X size={12} />
          </button>
        </div>
      </div>

      {/* Lines */}
      <div className="flex-1 overflow-y-auto px-3 py-1 font-mono text-xs">
        {terminalLines.length === 0 && (
          <div className="text-terminal-muted italic">
            No output yet. Run a topology to see execution logs.
          </div>
        )}
        {terminalLines.map((line, i) => {
          const time = new Date(line.timestamp).toLocaleTimeString('en-US', {
            hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit',
          });
          return (
            <div key={i} className="flex gap-2 leading-5 hover:bg-terminal-dark/50">
              <span className="text-terminal-muted shrink-0">{time}</span>
              <span
                className="shrink-0 font-bold"
                style={{ color: LEVEL_COLORS[line.level] ?? '#00ff41' }}
              >
                {LEVEL_PREFIX[line.level] ?? '[???]'}
              </span>
              {line.blockId && (
                <span className="text-cyan-info shrink-0">{line.blockId}</span>
              )}
              <span style={{ color: LEVEL_COLORS[line.level] ?? '#00ff41' }}>
                {line.message}
              </span>
            </div>
          );
        })}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
