import { useState, useMemo } from 'react';
import { Search, ChevronDown, ChevronRight } from 'lucide-react';
import { useStore } from '../store';
import type { BlockCatalogEntry } from '../types';

const CATEGORY_ORDER = [
  'input', 'processing', 'retrieval', 'memory', 'action',
  'browser', 'vision', 'github', 'logging', 'personality',
  'llm', 'control', 'output',
];

const CATEGORY_ICONS: Record<string, string> = {
  input: '📥',
  processing: '⚙️',
  retrieval: '🔍',
  memory: '🧠',
  action: '⚡',
  browser: '🌐',
  vision: '👁️',
  github: '🐙',
  logging: '📊',
  personality: '🎭',
  llm: '🤖',
  control: '🔀',
  output: '📤',
};

export default function BlockPalette() {
  const { catalog, catalogLoading, addBlock } = useStore();
  const [search, setSearch] = useState('');
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());

  /* ── Group by category ───────────────────────────────────────────── */
  const grouped = useMemo(() => {
    const map = new Map<string, BlockCatalogEntry[]>();
    const q = search.toLowerCase();
    for (const entry of catalog) {
      if (q && !entry.class_name.toLowerCase().includes(q) && !entry.metadata.name.toLowerCase().includes(q) && !entry.metadata.description.toLowerCase().includes(q)) {
        continue;
      }
      const cat = entry.metadata.category;
      if (!map.has(cat)) map.set(cat, []);
      map.get(cat)!.push(entry);
    }
    // Sort categories
    const sorted = new Map<string, BlockCatalogEntry[]>();
    for (const cat of CATEGORY_ORDER) {
      if (map.has(cat)) sorted.set(cat, map.get(cat)!);
    }
    // Add any remaining categories not in order
    for (const [cat, entries] of map) {
      if (!sorted.has(cat)) sorted.set(cat, entries);
    }
    return sorted;
  }, [catalog, search]);

  const toggleCategory = (cat: string) => {
    const next = new Set(collapsed);
    next.has(cat) ? next.delete(cat) : next.add(cat);
    setCollapsed(next);
  };

  const handleDragStart = (e: React.DragEvent, className: string) => {
    e.dataTransfer.setData('application/agent-block', className);
    e.dataTransfer.effectAllowed = 'move';
  };

  return (
    <div className="panel w-60 flex flex-col border-r border-terminal-border overflow-hidden">
      {/* Header */}
      <div className="panel-header flex items-center gap-2">
        <span>BLOCKS</span>
        <span className="ml-auto text-xs" style={{ color: '#777' }}>{catalog.length}</span>
      </div>

      {/* Search */}
      <div className="p-2 border-b border-terminal-border">
        <div className="flex items-center gap-1">
          <Search size={14} className="text-terminal-muted" />
          <input
            className="flex-1 bg-transparent border-none text-[13px] focus:ring-0 focus:shadow-none"
            placeholder="search blocks..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      {/* List */}
      <div className="flex-1 overflow-y-auto">
        {catalogLoading ? (
          <div className="p-4 text-center text-[13px] cursor-blink" style={{ color: '#666' }}>
            Loading catalog...
          </div>
        ) : (
          Array.from(grouped).map(([cat, entries]) => (
            <div key={cat}>
              {/* Category header */}
              <button
                className="w-full flex items-center gap-2 px-3 py-2 text-xs uppercase tracking-widest hover:bg-terminal-dark text-left"
                onClick={() => toggleCategory(cat)}
              >
                {collapsed.has(cat) ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
                <span>{CATEGORY_ICONS[cat] ?? '📦'}</span>
                <span className="text-phosphor-dim">{cat}</span>
                <span className="ml-auto" style={{ color: '#666' }}>{entries.length}</span>
              </button>

              {/* Blocks */}
              {!collapsed.has(cat) && entries.map((entry) => (
                <div
                  key={entry.class_name}
                  className="flex items-center gap-2 px-4 py-1.5 cursor-grab hover:bg-terminal-dark transition-colors"
                  draggable
                  onDragStart={(e) => handleDragStart(e, entry.class_name)}
                  onDoubleClick={() => addBlock(entry.class_name)}
                  title={entry.metadata.description}
                >
                  <span className="text-sm">{entry.metadata.icon}</span>
                  <div className="flex-1 min-w-0">
                    <div className="text-[13px] truncate" style={{ color: entry.metadata.color }}>
                      {entry.metadata.name}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
