import type { AquiferBundle, PaletteMode } from '../types';

interface EwsValidationViewProps {
  bundle: AquiferBundle;
  paletteMode: PaletteMode;
}

export function EwsValidationView({ bundle, paletteMode }: EwsValidationViewProps) {
  const bayesCol = paletteMode === 'okabe-ito' ? '#CC79A7' : '#6b3fa0';
  const cvCol = paletteMode === 'okabe-ito' ? '#0072B2' : '#1d4e89';

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase text-[#9a7332]">Bayesian EWS AUC</div>
          <div className="font-serif text-2xl font-bold mt-1" style={{ color: bayesCol }}>
            {bundle.metrics.auc_bayesian_ews.toFixed(3)}
          </div>
          <div className="text-xs text-[#475569]">vs AR(1) {bundle.metrics.auc_ar1_trend.toFixed(3)}</div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase text-[#9a7332]">Spatial Block CV AUC</div>
          <div className="font-serif text-2xl font-bold mt-1" style={{ color: cvCol }}>
            {bundle.metrics.spatial_cv_auc.toFixed(3)}
          </div>
          <div className="text-xs text-[#475569]">12-fold leave-one-basin-out</div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase text-[#9a7332]">Weibull Survival C-Index</div>
          <div className="font-serif text-2xl font-bold text-[#0f766e] mt-1">
            {bundle.metrics.weibull_c_index.toFixed(3)}
          </div>
          <div className="text-xs text-[#475569]">Continuous-time hazard fit</div>
        </div>
        <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
          <div className="text-[11px] font-bold uppercase text-[#9a7332]">MCMC Convergence</div>
          <div className="font-serif text-2xl font-bold text-[#0f172a] mt-1">
            R̂ = {bundle.metrics.max_rhat.toFixed(4)}
          </div>
          <div className="text-xs text-[#475569]">4 chains × 1,500 draws</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Posterior Fixed Effects */}
        <div className="bg-white border border-[#d6d3cb] rounded p-5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
            R 4.5.2 HIERARCHICAL BAYESIAN MCMC
          </div>
          <h3 className="font-serif text-lg font-bold text-[#0f172a] mb-3">
            Posterior Fixed-Effect Log-Odds (90% Credible Intervals)
          </h3>
          <div className="space-y-3">
            {bundle.bayesian_params.map((p) => {
              const mapLeft = (v: number) => Math.max(0, Math.min(100, ((v + 2.5) / 5.0) * 100));
              const l = mapLeft(p.q05);
              const r = mapLeft(p.q95);
              const m = mapLeft(p.q50);
              return (
                <div key={p.parameter} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-medium text-[#0f172a]">{p.parameter}</span>
                    <span className="text-[#475569]">
                      {p.q50.toFixed(3)} [{p.q05.toFixed(2)}, {p.q95.toFixed(2)}] · R̂={p.rhat.toFixed(3)}
                    </span>
                  </div>
                  <div className="relative h-4 bg-[#f9f8f4] border border-[#e2e8f0] rounded">
                    <div className="absolute top-0 bottom-0 left-1/2 w-px bg-[#94a3b8]" />
                    <div
                      className="absolute top-1.5 h-1 rounded"
                      style={{ left: `${l}%`, width: `${Math.max(1, r - l)}%`, backgroundColor: bayesCol }}
                    />
                    <div
                      className="absolute top-0.5 w-3 h-3 rounded-full bg-white border-2 -ml-1.5"
                      style={{ left: `${m}%`, borderColor: bayesCol }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Leave-One-Basin-Out Spatial Block CV */}
        <div className="bg-white border border-[#d6d3cb] rounded p-5">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
            OUT-OF-BASIN TRANSFERABILITY
          </div>
          <h3 className="font-serif text-lg font-bold text-[#0f172a] mb-3">
            Leave-One-Basin-Out Spatial Block CV (Observed vs Predicted)
          </h3>
          <div className="overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead>
                <tr className="border-b border-[#d6d3cb] text-[#475569] bg-[#f9f8f4]">
                  <th className="py-1.5 px-2">Aquifer</th>
                  <th className="py-1.5 px-2">Collapsing</th>
                  <th className="py-1.5 px-2">Observed Rate</th>
                  <th className="py-1.5 px-2">OOF Pred Prob</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#f1f5f9]">
                {bundle.spatial_cv.map((r) => (
                  <tr key={r.aquifer_id}>
                    <td className="py-1.5 px-2 font-medium">{r.aquifer_id}</td>
                    <td className="py-1.5 px-2">{r.n_collapsing} / {r.n_cells}</td>
                    <td className="py-1.5 px-2">{(100 * r.observed_rate).toFixed(0)}%</td>
                    <td className="py-1.5 px-2 font-semibold" style={{ color: cvCol }}>
                      {(100 * r.mean_pred_prob).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
