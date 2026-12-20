import { useEffect, useState } from 'react';
import { Search, X } from 'lucide-react';
import type { AquiferRecord, WorkspaceTab } from '../types';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  aquifers: AquiferRecord[];
  onSelectBasin: (aquiferId: string) => void;
  onSelectTab: (tab: WorkspaceTab) => void;
}

export function CommandPalette({
  open,
  onClose,
  aquifers,
  onSelectBasin,
  onSelectTab,
}: CommandPaletteProps) {
  const [query, setQuery] = useState('');

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (open) onClose();
      } else if (e.key === 'Escape' && open) {
        onClose();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [open, onClose]);

  if (!open) return null;

  const q = query.trim().toLowerCase();
  const filtered = aquifers.filter(
    (a) =>
      a.aquifer_name.toLowerCase().includes(q) ||
      a.aquifer_id.toLowerCase().includes(q) ||
      a.region_iso.toLowerCase().includes(q) ||
      a.hydro_class.toLowerCase().includes(q)
  );

  return (
    <div className="fixed inset-0 z-50 bg-[#0f172a]/40 backdrop-blur-xs flex items-start justify-center pt-20 px-4">
      <div className="w-full max-w-lg bg-white border border-[#d6d3cb] rounded-md shadow-xl overflow-hidden">
        <div className="flex items-center gap-2 px-4 py-3 border-b border-[#e2e8f0]">
          <Search className="w-4 h-4 text-[#64748b]" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search aquifer basin, ISO country, or hydrogeology..."
            className="w-full text-sm text-[#0f172a] placeholder-[#64748b] focus:outline-none"
          />
          <button type="button" onClick={onClose} className="text-[#64748b] hover:text-[#0f172a] cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto divide-y divide-[#f1f5f9]">
          <div className="px-4 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#9a7332] bg-[#f9f8f4]">
            Benchmark Aquifers ({filtered.length})
          </div>
          {filtered.map((a) => (
            <button
              key={a.aquifer_id}
              type="button"
              onClick={() => {
                onSelectBasin(a.aquifer_id);
                onSelectTab('atlas');
                onClose();
              }}
              className="w-full px-4 py-2.5 flex items-center justify-between text-left hover:bg-[#f9f8f4] cursor-pointer"
            >
              <div>
                <div className="text-sm font-medium text-[#0f172a]">{a.aquifer_name}</div>
                <div className="text-xs text-[#64748b]">
                  {a.region_iso} · {a.hydro_class}
                </div>
              </div>
              <div className="text-right">
                <div className="text-xs font-semibold text-[#9f1d35]">
                  Hazard {(100 * a.mean_hazard).toFixed(0)}%
                </div>
                <div className="text-[11px] text-[#475569]">
                  ISLF {(100 * a.mean_islf).toFixed(0)}% · {a.mean_lead_mo.toFixed(1)} mo
                </div>
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
