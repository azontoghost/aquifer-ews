import type { AquiferBundle, PaletteMode } from '../types';

interface EconometricsViewProps {
  bundle: AquiferBundle;
  paletteMode: PaletteMode;
}

export function EconometricsView({ bundle, paletteMode }: EconometricsViewProps) {
  const primaryCol = paletteMode === 'okabe-ito' ? '#0072B2' : '#1d4e89';
  const accentCol = paletteMode === 'okabe-ito' ? '#D55E00' : '#9f1d35';

  const ev = bundle.event_study;
  const w = 480;
  const h = 220;
  const pad = { l: 46, r: 16, t: 18, b: 30 };
  const minY = Math.min(...ev.map((d) => d.ci_low), -0.15);
  const maxY = Math.max(...ev.map((d) => d.ci_high), 0.45);
  const sx = (i: number) => pad.l + (i / Math.max(1, ev.length - 1)) * (w - pad.l - pad.r);
  const sy = (v: number) => pad.t + ((maxY - v) / Math.max(1e-6, maxY - minY)) * (h - pad.t - pad.b);

  const linePath = ev.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(i).toFixed(1)},${sy(d.beta).toFixed(1)}`).join(' ');
  const areaPath =
    ev.map((d, i) => `${i === 0 ? 'M' : 'L'}${sx(i).toFixed(1)},${sy(d.ci_high).toFixed(1)}`).join(' ') +
    ' ' +
    [...ev]
      .reverse()
      .map((d, i) => `L${sx(ev.length - 1 - i).toFixed(1)},${sy(d.ci_low).toFixed(1)}`)
      .join(' ') +
    ' Z';

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Staggered DiD Event Study */}
        <div className="bg-white border border-[#d6d3cb] rounded p-5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
            STATA 17 MP · CONLEY 250 KM HAC
          </div>
          <h3 className="font-serif text-lg font-bold text-[#0f172a] mb-3">
            Staggered DiD Event Study Around Subsidy Adoption
          </h3>
          <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-auto">
            <line x1={pad.l} y1={sy(0)} x2={w - pad.r} y2={sy(0)} stroke="#64748b" strokeDasharray="3 3" strokeWidth={1} />
            <path d={areaPath} fill={primaryCol} fillOpacity={0.14} />
            <path d={linePath} fill="none" stroke={primaryCol} strokeWidth={2.2} />
            {ev.map((d, i) => (
              <circle key={d.rel_year} cx={sx(i)} cy={sy(d.beta)} r={4} fill="#ffffff" stroke={primaryCol} strokeWidth={1.8} />
            ))}
            <line x1={pad.l} y1={pad.t} x2={pad.l} y2={h - pad.b} stroke="#94a3b8" strokeWidth={0.85} />
            <line x1={pad.l} y1={h - pad.b} x2={w - pad.r} y2={h - pad.b} stroke="#94a3b8" strokeWidth={0.85} />
            {ev.map((d, i) => (
              <text key={d.rel_year} x={sx(i)} y={h - 10} textAnchor="middle" fontSize="9.5" fill="#475569">
                {d.rel_year}
              </text>
            ))}
            <text x={pad.l - 6} y={sy(maxY) + 4} textAnchor="end" fontSize="9.5" fill="#475569">{maxY.toFixed(2)}</text>
            <text x={pad.l - 6} y={sy(0) + 3} textAnchor="end" fontSize="9.5" fill="#475569">0.00</text>
          </svg>
        </div>

        {/* Rambachan-Roth Honest DiD + Cohort ATTs */}
        <div className="bg-white border border-[#d6d3cb] rounded p-5 space-y-4">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
              RAMBACHAN–ROTH HONEST DID &amp; COHORT ATT
            </div>
            <h3 className="font-serif text-lg font-bold text-[#0f172a]">
              Pre-Trend Violation Sensitivity (Breakdown M̄ = {bundle.metrics.breakdown_mbar.toFixed(2)})
            </h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-[#d6d3cb] text-[#475569] bg-[#f9f8f4]">
                  <th className="py-2 px-2">M̄ Bound</th>
                  <th className="py-2 px-2">Post ATT</th>
                  <th className="py-2 px-2">95% Robust CI</th>
                  <th className="py-2 px-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#f1f5f9]">
                {bundle.honest_did.map((r) => (
                  <tr key={r.mbar}>
                    <td className="py-1.5 px-2 font-semibold">{r.mbar.toFixed(1)}</td>
                    <td className="py-1.5 px-2">+{r.att_post_avg.toFixed(3)}</td>
                    <td className="py-1.5 px-2">[{r.ci_low.toFixed(3)}, {r.ci_high.toFixed(3)}]</td>
                    <td className="py-1.5 px-2">
                      <span
                        className="px-2 py-0.5 rounded text-[10px] font-semibold"
                        style={{
                          backgroundColor: r.robust_positive ? '#ecfdf5' : '#fef2f2',
                          color: r.robust_positive ? '#0f766e' : accentCol,
                        }}
                      >
                        {r.robust_positive ? 'Robust > 0' : 'Crosses 0'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="text-xs text-[#475569] bg-[#f9f8f4] border border-[#e2e8f0] rounded p-3">
            Weighted Cohort ATT across 6 staggered adoption waves: <strong>+{bundle.metrics.weighted_cohort_att_inel.toFixed(3)}</strong> inelastic threshold crossing and <strong>+{bundle.metrics.weighted_cohort_att_vel_mm_yr.toFixed(1)} mm/yr</strong> subsidence velocity.
          </div>
        </div>
      </div>

      {/* Pooled Stata HDFE Table */}
      <div className="bg-white border border-[#d6d3cb] rounded p-5">
        <h3 className="font-serif text-lg font-bold text-[#0f172a] mb-3">
          Pooled High-Dimensional Fixed-Effects Estimates (N = 69,120 Cell-Months)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="border-b border-[#d6d3cb] text-[#475569] bg-[#f9f8f4]">
                <th className="py-2 px-3">Outcome</th>
                <th className="py-2 px-3">Covariate</th>
                <th className="py-2 px-3">Estimate (β)</th>
                <th className="py-2 px-3">Two-Way SE</th>
                <th className="py-2 px-3">Conley 250 km SE</th>
                <th className="py-2 px-3">Conley t-stat</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f1f5f9]">
              {bundle.stata_summary.map((row, idx) => (
                <tr key={idx}>
                  <td className="py-2 px-3 font-medium text-[#0f172a]">{row.outcome}</td>
                  <td className="py-2 px-3 text-[#475569]">{row.term}</td>
                  <td className="py-2 px-3 font-semibold">{row.beta >= 0 ? `+${row.beta.toFixed(4)}` : row.beta.toFixed(4)}</td>
                  <td className="py-2 px-3">{row.se_twoway.toFixed(4)}</td>
                  <td className="py-2 px-3">{row.se_conley.toFixed(4)}</td>
                  <td className="py-2 px-3 font-semibold" style={{ color: Math.abs(row.t_conley) > 2 ? primaryCol : '#64748b' }}>
                    {row.t_conley.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
