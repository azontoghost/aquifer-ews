import { useEffect, useState } from 'react';
import { TopNav } from './components/TopNav';
import { AtlasView } from './components/AtlasView';
import { SandboxView } from './components/SandboxView';
import { EconometricsView } from './components/EconometricsView';
import { EwsValidationView } from './components/EwsValidationView';
import { StoryPipelineView } from './components/StoryPipelineView';
import { CommandPalette } from './components/CommandPalette';
import type { AquiferBundle, PaletteMode, WorkspaceTab } from './types';

export function App() {
  const [bundle, setBundle] = useState<AquiferBundle | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('atlas');
  const [selectedBasinId, setSelectedBasinId] = useState<string>('US_CV');
  const [paletteMode, setPaletteMode] = useState<PaletteMode>('editorial');
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const b = params.get('basin');
    if (b) setSelectedBasinId(b);

    fetch(`${import.meta.env.BASE_URL}data/aquifer_ews_bundle.json`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data: AquiferBundle) => {
        setBundle(data);
        if (b && data.aquifers.some((a) => a.aquifer_id === b)) {
          setSelectedBasinId(b);
        }
      })
      .catch((err) => setError(String(err)));
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const handleExportSnapshot = () => {
    if (!bundle) return;
    const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'aquifer_ews_snapshot.json';
    a.click();
  };

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 text-sm text-[#9f1d35]">
        Failed to load Aquifer-EWS data bundle: {error}
      </div>
    );
  }

  if (!bundle) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 text-sm text-[#475569]">
        Loading Aquifer-EWS Global Observatory...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#ffffff] text-[#0f172a] flex flex-col">
      <TopNav
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        paletteMode={paletteMode}
        onTogglePalette={() => setPaletteMode((m) => (m === 'editorial' ? 'okabe-ito' : 'editorial'))}
        onOpenPalette={() => setPaletteOpen(true)}
        onExportSnapshot={handleExportSnapshot}
      />

      <main className="flex-1 max-w-[1440px] w-full mx-auto px-6 py-6">
        {activeTab === 'atlas' && (
          <AtlasView
            bundle={bundle}
            selectedBasinId={selectedBasinId}
            onSelectBasin={setSelectedBasinId}
            paletteMode={paletteMode}
          />
        )}
        {activeTab === 'sandbox' && (
          <SandboxView
            bundle={bundle}
            selectedBasinId={selectedBasinId}
            onSelectBasin={setSelectedBasinId}
            paletteMode={paletteMode}
          />
        )}
        {activeTab === 'econometrics' && (
          <EconometricsView bundle={bundle} paletteMode={paletteMode} />
        )}
        {activeTab === 'ews' && (
          <EwsValidationView bundle={bundle} paletteMode={paletteMode} />
        )}
        {activeTab === 'story' && <StoryPipelineView bundle={bundle} />}
      </main>

      <footer className="border-t border-[#e2e8f0] bg-[#f9f8f4] py-4 px-6 text-xs text-[#64748b]">
        <div className="max-w-[1440px] mx-auto flex flex-wrap justify-between gap-2">
          <span>
            Aquifer-EWS · Samuel Asumadu Sarkodie (El99Link Research and Technologies LTD, Kumasi, Ghana · ORCID 0000-0001-5035-5983)
          </span>
          <span>12 Global Aquifers · 240 Cells (5 km EPSG:6933) · 2002–2025</span>
        </div>
      </footer>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        aquifers={bundle.aquifers}
        onSelectBasin={setSelectedBasinId}
        onSelectTab={setActiveTab}
      />
    </div>
  );
}
export default App;
