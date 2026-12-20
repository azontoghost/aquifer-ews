import { Download, Search, Eye } from 'lucide-react';
import type { PaletteMode, WorkspaceTab } from '../types';

interface TopNavProps {
  activeTab: WorkspaceTab;
  onSelectTab: (tab: WorkspaceTab) => void;
  paletteMode: PaletteMode;
  onTogglePalette: () => void;
  onOpenPalette: () => void;
  onExportSnapshot: () => void;
}

const NAV_ITEMS: { id: WorkspaceTab; label: string }[] = [
  { id: 'atlas', label: 'Global Atlas' },
  { id: 'sandbox', label: 'Policy Sandbox' },
  { id: 'econometrics', label: 'Causal Attribution' },
  { id: 'ews', label: 'Bayesian EWS' },
  { id: 'story', label: 'Story & Pipeline' },
];

export function TopNav({
  activeTab,
  onSelectTab,
  paletteMode,
  onTogglePalette,
  onOpenPalette,
  onExportSnapshot,
}: TopNavProps) {
  return (
    <header className="sticky top-0 z-30 bg-[#ffffff]/95 backdrop-blur-sm border-b border-[#d6d3cb]">
      <div className="max-w-[1440px] mx-auto px-6 h-14 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onSelectTab('atlas')}
          className="font-serif text-lg font-bold tracking-tight text-[#0f172a] whitespace-nowrap shrink-0 cursor-pointer"
        >
          Aquifer-EWS
        </button>

        <nav aria-label="Primary research layers" className="flex items-center gap-5 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`relative py-4 text-sm font-medium transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  isActive ? 'text-[#1d4e89]' : 'text-[#475569] hover:text-[#0f172a]'
                }`}
              >
                {item.label}
                {isActive && (
                  <span aria-hidden="true" className="absolute bottom-0 left-0 right-0 h-0.5 bg-[#1d4e89]" />
                )}
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={onOpenPalette}
            title="Search basins or jump (Ctrl+K)"
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-[#475569] bg-[#f9f8f4] hover:bg-[#efeae0] border border-[#d6d3cb] rounded cursor-pointer"
          >
            <Search className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Basins</span>
            <kbd className="text-[10px] px-1 bg-white border border-[#d6d3cb] rounded">⌘K</kbd>
          </button>

          <button
            type="button"
            onClick={onTogglePalette}
            title="Toggle colorblind-safe palette (Okabe-Ito)"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium border rounded cursor-pointer ${
              paletteMode === 'okabe-ito'
                ? 'bg-[#0f766e] text-white border-[#0f766e]'
                : 'bg-[#f9f8f4] text-[#475569] border-[#d6d3cb] hover:bg-[#efeae0]'
            }`}
          >
            <Eye className="w-3.5 h-3.5" />
            <span className="hidden md:inline">{paletteMode === 'okabe-ito' ? 'Okabe-Ito' : 'Editorial'}</span>
          </button>

          <button
            type="button"
            onClick={onExportSnapshot}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-medium text-white bg-[#1d4e89] hover:bg-[#163c6b] rounded transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Export JSON
          </button>
        </div>
      </div>
    </header>
  );
}
