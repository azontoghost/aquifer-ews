import { useEffect, useMemo, useState } from 'react';
import { geoEqualEarth, geoGraticule10, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
import { Share2, Download, Check, X } from 'lucide-react';
import type { AquiferBundle, AquiferRecord, PaletteMode, SeriesPoint } from '../types';

interface AtlasViewProps {
  bundle: AquiferBundle;
  selectedBasinId: string;
  onSelectBasin: (id: string) => void;
  paletteMode: PaletteMode;
}

export function AtlasView({
  bundle,
  selectedBasinId,
  onSelectBasin,
  paletteMode,
}: AtlasViewProps) {
  const [countries, setCountries] = useState<GeoJSON.FeatureCollection | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);
  const [copiedBib, setCopiedBib] = useState(false);

  useEffect(() => {
    import('world-atlas/countries-110m.json').then((topo: any) => {
      const fc = feature(topo.default ?? topo, (topo.default ?? topo).objects.countries) as unknown as GeoJSON.FeatureCollection;
      setCountries({
        ...fc,
        features: fc.features.filter((f: any) => String(f.id) !== '010'),
      });
    });
  }, []);

  const width = 920;
  const height = 470;
  const projection = useMemo(
    () => geoEqualEarth().fitExtent([[22, 16], [width - 22, height - 16]], { type: 'Sphere' }),
    []
  );
  const pathGen = useMemo(() => geoPath(projection), [projection]);
  const graticulePath = useMemo(() => pathGen(geoGraticule10()) || '', [pathGen]);
  const spherePath = useMemo(() => pathGen({ type: 'Sphere' }) || '', [pathGen]);

  const activeBasin: AquiferRecord =
    bundle.aquifers.find((a) => a.aquifer_id === selectedBasinId) ?? bundle.aquifers[0];
  const basinSeries: SeriesPoint[] = bundle.series[activeBasin.aquifer_id] ?? [];

  const hazardColor = (h: number) => {
    if (paletteMode === 'okabe-ito') {
      if (h >= 0.8) return '#D55E00';
      if (h >= 0.5) return '#E69F00';
      if (h >= 0.25) return '#56B4E9';
      return '#009E73';
    }
    if (h >= 0.85) return '#7a1632';
    if (h >= 0.65) return '#b5383c';
    if (h >= 0.4) return '#d99252';
    return '#e5cca3';
  };

  const pinnCol = paletteMode === 'okabe-ito' ? '#0072B2' : '#1d4e89';
  const graceCol = paletteMode === 'okabe-ito' ? '#E69F00' : '#c86d2d';
  const shockCol = paletteMode === 'okabe-ito' ? '#D55E00' : '#9f1d35';

  const handleCopyShareUrl = () => {
    const url = `${window.location.origin}${window.location.pathname}?basin=${activeBasin.aquifer_id}`;
    navigator.clipboard.writeText(url);
    setCopiedLink(true);
    setTimeout(() => setCopiedLink(false), 1800);
  };

  const handleCopyBibtex = () => {
    const bib = `@software{sarkodie2026aquiferews,\n  author = {Sarkodie, Samuel Asumadu},\n  title = {Aquifer-EWS: Physics-Informed Downscaling, Causal Policy Attribution, and Bayesian Early Warning of Irreversible Aquifer Compaction},\n  year = {2026},\n  doi = {10.5281/zenodo.25467410},\n  url = {https://doi.org/10.5281/zenodo.25467410}\n}`;
    navigator.clipboard.writeText(bib);
    setCopiedBib(true);
    setTimeout(() => setCopiedBib(false), 1800);
  };

  const handleDownloadCsv = () => {
    const header = 'ym,t,pinn_head_m,coarse_head_m,subsidence_mm,islf,ar1\n';
    const rows = basinSeries
      .map((r) => `${r.ym},${r.t},${r.pinn_head_m},${r.coarse_head_m},${r.subsidence_mm},${r.islf},${r.ar1 ?? ''}`)
      .join('\n');
    const blob = new Blob([header + rows], { type: 'text/csv;charset=utf-8;' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${activeBasin.aquifer_id}_timeseries.csv`;
    a.click();
  };

  // Dual-line SVG chart geometry for active basin
  const cw = 400;
  const ch = 185;
  const pad = { l: 38, r: 12, t: 14, b: 26 };
  const allHeads = basinSeries.flatMap((d) => [d.pinn_head_m, d.coarse_head_m]).concat([activeBasin.h_star_m]);
  const minH = Math.min(...allHeads, -10);
  const maxH = Math.max(...allHeads, 2);
  const sx = (i: number) => pad.l + (i / Math.max(1, basinSeries.length - 1)) * (cw - pad.l - pad.r);
  const sy = (v: number) => pad.t + ((maxH - v) / Math.max(1e-6, maxH - minH)) * (ch - pad.t - pad.b);

  const pinnPath = basinSeries.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(i).toFixed(1)},${sy(d.pinn_head_m).toFixed(1)}`).join(' ');
  const gracePath = basinSeries.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(i).toFixed(1)},${sy(d.coarse_head_m).toFixed(1)}`).join(' ');
  const hStarY = sy(activeBasin.h_star_m);

  return (
    <div className="space-y-6">
      {/* Top KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">Mascon Water Closure</div>
          <div className="font-serif text-2xl font-bold text-[#0f172a] mt-1">
            {bundle.metrics.max_mascon_mass_error_mm.toExponential(2)} mm
          </div>
          <div className="text-xs text-[#475569] mt-0.5">{bundle.metrics.ensemble_members}-member PINN ensemble</div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">Clay-Rich ISLF (2020–25)</div>
          <div className="font-serif text-2xl font-bold text-[#9f1d35] mt-1">
            {(100 * bundle.metrics.clay_rich_mean_islf_2020_2025).toFixed(1)}%
          </div>
          <div className="text-xs text-[#475569] mt-0.5">
            {(100 * bundle.metrics.masked_share).toFixed(1)}% masked by coarse GRACE
          </div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">Mean Early-Warning Lead</div>
          <div className="font-serif text-2xl font-bold text-[#1d4e89] mt-1">
            {bundle.metrics.mean_ews_lead_time_mo.toFixed(1)} mo
          </div>
          <div className="text-xs text-[#475569] mt-0.5">
            IQR {bundle.metrics.iqr_lead_q25.toFixed(0)}–{bundle.metrics.iqr_lead_q75.toFixed(0)} months
          </div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">Bayesian / Spatial CV AUC</div>
          <div className="font-serif text-2xl font-bold text-[#0f766e] mt-1">
            {bundle.metrics.auc_bayesian_ews.toFixed(3)} / {bundle.metrics.spatial_cv_auc.toFixed(3)}
          </div>
          <div className="text-xs text-[#475569] mt-0.5">Weibull C-index: {bundle.metrics.weibull_c_index.toFixed(3)}</div>
        </div>
      </div>

      {/* Map + Side Drawer */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <div className="xl:col-span-7 bg-white border border-[#d6d3cb] rounded p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
                EQUAL EARTH PROJECTION (EPSG:8857)
              </div>
              <h2 className="font-serif text-lg font-bold text-[#0f172a]">
                Global Aquifer Compaction &amp; Tipping Atlas
              </h2>
            </div>
            <span className="text-xs text-[#64748b]">Click any basin marker</span>
          </div>

          <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto">
            <path d={spherePath} fill="#eef4f8" stroke="#b08d57" strokeWidth={1.3} />
            <path d={graticulePath} fill="none" stroke="#dbe5ee" strokeWidth={0.5} />
            {countries?.features.map((f, idx) => (
              <path
                key={f.id ?? idx}
                d={pathGen(f as any) || ''}
                fill="#f4f1ea"
                stroke="#cbd5e1"
                strokeWidth={0.55}
              />
            ))}
            {bundle.aquifers.map((aq) => {
              const pt = projection([aq.lon, aq.lat]);
              if (!pt) return null;
              const isSel = aq.aquifer_id === activeBasin.aquifer_id;
              const r = 6 + 14 * aq.mean_islf;
              return (
                <g
                  key={aq.aquifer_id}
                  className="cursor-pointer"
                  onClick={() => onSelectBasin(aq.aquifer_id)}
                >
                  {isSel && (
                    <circle cx={pt[0]} cy={pt[1]} r={r + 5} fill="none" stroke="#0f172a" strokeWidth={1.8} strokeDasharray="3 2" />
                  )}
                  <circle
                    cx={pt[0]}
                    cy={pt[1]}
                    r={r}
                    fill={hazardColor(aq.mean_hazard)}
                    stroke="#0f172a"
                    strokeWidth={isSel ? 1.8 : 1.0}
                    fillOpacity={0.9}
                  >
                    <title>{`${aq.aquifer_name} | Hazard ${(100 * aq.mean_hazard).toFixed(0)}% | ISLF ${(100 * aq.mean_islf).toFixed(0)}%`}</title>
                  </circle>
                </g>
              );
            })}
          </svg>
        </div>

        {/* Basin Scorecard Drawer */}
        <div className="xl:col-span-5 bg-[#f9f8f4] border border-[#d6d3cb] rounded p-5 flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
                  BASIN SCORECARD · {activeBasin.region_iso} · {activeBasin.hydro_class}
                </div>
                <h3 className="font-serif text-xl font-bold text-[#0f172a]">{activeBasin.aquifer_name}</h3>
              </div>
              <button
                type="button"
                onClick={handleCopyShareUrl}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-white border border-[#d6d3cb] rounded hover:bg-[#efeae0] cursor-pointer"
              >
                {copiedLink ? <Check className="w-3.5 h-3.5 text-[#0f766e]" /> : <Share2 className="w-3.5 h-3.5" />}
                {copiedLink ? 'Copied URL' : 'Share'}
              </button>
            </div>

            <div className="grid grid-cols-3 gap-2.5 mt-4">
              <div className="bg-white border border-[#e2e8f0] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#64748b]">Inelastic Hazard</div>
                <div className="font-serif text-lg font-bold text-[#9f1d35]">
                  {(100 * activeBasin.mean_hazard).toFixed(1)}%
                </div>
                <div className="text-[10px] text-[#64748b]">
                  90% CrI [{(100 * activeBasin.hazard_q05).toFixed(0)}–{(100 * activeBasin.hazard_q95).toFixed(0)}%]
                </div>
              </div>
              <div className="bg-white border border-[#e2e8f0] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#64748b]">ISLF (2020–25)</div>
                <div className="font-serif text-lg font-bold text-[#1d4e89]">
                  {(100 * activeBasin.mean_islf).toFixed(1)}%
                </div>
                <div className="text-[10px] text-[#64748b]">
                  Clay b₀ = {activeBasin.clay_thickness_m.toFixed(0)} m
                </div>
              </div>
              <div className="bg-white border border-[#e2e8f0] rounded p-2.5">
                <div className="text-[10px] uppercase text-[#64748b]">EWS Lead Time</div>
                <div className="font-serif text-lg font-bold text-[#0f766e]">
                  {activeBasin.mean_lead_mo.toFixed(1)} mo
                </div>
                <div className="text-[10px] text-[#64748b]">
                  Vel: {activeBasin.mean_sub_vel.toFixed(0)} mm/yr
                </div>
              </div>
            </div>

            {/* Dual-Line Head Trajectory */}
            <div className="bg-white border border-[#e2e8f0] rounded p-3 mt-4">
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="font-semibold text-[#0f172a]">Hotspot Head: 5 km PINN vs Coarse GRACE</span>
                <span className="text-[11px] text-[#64748b]">h* = {activeBasin.h_star_m.toFixed(1)} m</span>
              </div>
              <svg viewBox={`0 0 ${cw} ${ch}`} className="w-full h-auto">
                <line x1={pad.l} y1={hStarY} x2={cw - pad.r} y2={hStarY} stroke={shockCol} strokeDasharray="3 3" strokeWidth={1.1} />
                <path d={gracePath} fill="none" stroke={graceCol} strokeWidth={1.7} strokeDasharray="4 3" />
                <path d={pinnPath} fill="none" stroke={pinnCol} strokeWidth={2.0} />
                <line x1={pad.l} y1={pad.t} x2={pad.l} y2={ch - pad.b} stroke="#94a3b8" strokeWidth={0.8} />
                <line x1={pad.l} y1={ch - pad.b} x2={cw - pad.r} y2={ch - pad.b} stroke="#94a3b8" strokeWidth={0.8} />
                <text x={pad.l - 4} y={sy(maxH) + 4} textAnchor="end" fontSize="9" fill="#64748b">{maxH.toFixed(0)}m</text>
                <text x={pad.l - 4} y={sy(minH)} textAnchor="end" fontSize="9" fill="#64748b">{minH.toFixed(0)}m</text>
                <text x={pad.l} y={ch - 8} fontSize="9" fill="#64748b">2002</text>
                <text x={cw - pad.r} y={ch - 8} textAnchor="end" fontSize="9" fill="#64748b">2025</text>
              </svg>
              <div className="flex items-center gap-4 text-[11px] text-[#475569] mt-1">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: pinnCol }} /> 5 km PINN
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: graceCol }} /> Coarse GRACE
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: shockCol }} /> Preconsolidation h*
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#e2e8f0]">
            <button
              type="button"
              onClick={handleDownloadCsv}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white border border-[#d6d3cb] rounded hover:bg-[#efeae0] cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              Basin CSV
            </button>
            <button
              type="button"
              onClick={handleCopyBibtex}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white border border-[#d6d3cb] rounded hover:bg-[#efeae0] cursor-pointer"
            >
              {copiedBib ? <Check className="w-3.5 h-3.5 text-[#0f766e]" /> : <X className="w-3.5 h-3.5 hidden" />}
              {copiedBib ? 'Copied BibTeX' : 'Copy BibTeX'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
