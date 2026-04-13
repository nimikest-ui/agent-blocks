/* ── API client for Flask backend ───────────────────────────────────── */
import type { BlockCatalogEntry, Topology, DiagMessage } from './types';

const BASE = '/api';

async function apiFetch<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json();
}

/* ── Block catalog ─────────────────────────────────────────────────────── */
export async function fetchBlocks(): Promise<BlockCatalogEntry[]> {
  return apiFetch<BlockCatalogEntry[]>('/blocks');
}

/* ── Topology CRUD ─────────────────────────────────────────────────────── */
export async function listTopologies(): Promise<string[]> {
  return apiFetch<string[]>('/topology/list');
}

export async function loadTopology(name: string): Promise<Topology> {
  return apiFetch<Topology>(`/topology/${encodeURIComponent(name)}`);
}

export async function saveTopology(topo: Topology): Promise<{ ok: boolean }> {
  return apiFetch('/topology/save', {
    method: 'POST',
    body: JSON.stringify(topo),
  });
}

/* ── Validation ────────────────────────────────────────────────────────── */
export async function validateTopology(topo: Topology): Promise<DiagMessage[]> {
  return apiFetch<DiagMessage[]>('/topology/validate', {
    method: 'POST',
    body: JSON.stringify(topo),
  });
}

/* ── Execution via SSE ─────────────────────────────────────────────────── */
export function runTopology(
  topo: Topology,
  onEvent: (event: { type: string; data: Record<string, unknown> }) => void,
  onDone: () => void,
  onError: (err: string) => void,
): () => void {
  const ctrl = new AbortController();

  fetch(`${BASE}/topology/run`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(topo),
    signal: ctrl.signal,
  })
    .then(async (res) => {
      if (!res.ok) {
        onError(`HTTP ${res.status}`);
        return;
      }
      const reader = res.body?.getReader();
      if (!reader) return;
      const decoder = new TextDecoder();
      let buf = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split('\n');
        buf = lines.pop() ?? '';
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const parsed = JSON.parse(line.slice(6));
              if (parsed.type === 'done') {
                onDone();
              } else {
                onEvent(parsed);
              }
            } catch { /* skip malformed */ }
          }
        }
      }
      onDone();
    })
    .catch((err) => {
      if (err.name !== 'AbortError') onError(String(err));
    });

  return () => ctrl.abort();
}

/* ── Spawn topology in a new terminal window ───────────────────────────── */
export async function runTopologyInTerminal(topo: Topology): Promise<{ ok: boolean; pid?: number; log?: string; script?: string; error?: string }> {
  const res = await fetch(`${BASE}/topology/run-terminal`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(topo),
  });
  return res.json();
}
