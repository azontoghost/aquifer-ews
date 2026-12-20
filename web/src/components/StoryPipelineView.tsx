import { useEffect, useRef } from 'react';
import katex from 'katex';
import type { AquiferBundle } from '../types';

function TexBlock({ tex }: { tex: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (ref.current) {
      katex.render(tex, ref.current, { displayMode: true, throwOnError: false });
    }
  }, [tex]);
  return <div ref={ref} className="overflow-x-auto py-2" />;
}

export function StoryPipelineView({ bundle }: { bundle: AquiferBundle }) {
  const steps = [
    {
      tag: 'HYPOTHESIS H1 · PYTHON PINN',
      title: '1. Sub-Grid Cone-of-Depression Masking',
      body: `Coarse 300 km GRACE mascons average pumping cones with surrounding recharge margins, masking ${(100 * bundle.metrics.masked_share).toFixed(1)}% of sub-grid preconsolidation threshold crossings. Our 5-member mass-conserving PINN ensemble enforces exact mascon closure (${bundle.metrics.max_mascon_mass_error_mm.toExponential(2)} mm residual) and reveals ${(100 * bundle.metrics.clay_rich_mean_islf_2020_2025).toFixed(1)}% irreversible storage loss in clay-rich alluvial basins.`,
      tex: String.raw`\widetilde{\Delta G}_{g,t} = \widehat{\Delta G}_{g,t}^{\mathrm{NN}} + \frac{w_g}{\sum_{k\in\mathcal{G}(c)} a_k w_k}\left[\Delta\mathrm{TWS}_{c,t} - \sum_{k\in\mathcal{G}(c)} a_k\left(\Delta\mathrm{SM}_{k,t} + \Delta\mathrm{SWE}_{k,t} + \widehat{\Delta G}_{k,t}^{\mathrm{NN}}\right)\right]`,
    },
    {
      tag: 'HYPOTHESIS H2 · STATA 17 MP',
      title: '2. Energy Subsidies & Crop Shocks Amplify Drought Collapse',
      body: `Staggered difference-in-differences with Conley 250 km spatial-temporal HAC inference confirms that flat-rate agricultural electricity subsidies accelerate subsidence by +219 mm/yr and compound severe droughts by +59 mm/yr, remaining robust up to Rambachan–Roth pre-trend bound M̄ = ${bundle.metrics.breakdown_mbar.toFixed(2)}.`,
      tex: String.raw`I_{g,t}^{\mathrm{inel}} = \beta_1 \mathrm{ElecSubsidy}_{g,t} + \beta_2 \mathrm{CropShock}_{g,t} + \beta_3 \mathrm{Drought}_{g,t} + \beta_4 (\mathrm{ElecSubsidy}_{g,t}\times\mathrm{Drought}_{g,t}) + \gamma_g + \delta_t + \varepsilon_{g,t}`,
    },
    {
      tag: 'HYPOTHESIS H3 · R 4.5.2',
      title: '3. Critical Slowing Down Provides 12–36 Months Early Warning',
      body: `As hydraulic head approaches preconsolidation head h*, recovery slows down. Rolling 36-month detrended head AR(1) and variance coupled with policy elasticities achieve Bayesian ROC AUC = ${bundle.metrics.auc_bayesian_ews.toFixed(3)} (Spatial Block CV AUC = ${bundle.metrics.spatial_cv_auc.toFixed(3)}) with a mean lead time of ${bundle.metrics.mean_ews_lead_time_mo.toFixed(1)} months.`,
      tex: String.raw`\rho_{1,g}(t) = \mathrm{Corr}(\tilde{h}_{g,t}, \tilde{h}_{g,t-1}), \qquad \sigma_g^2(t) = \mathrm{Var}(\tilde{h}_{g,t})`,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="space-y-4">
        {steps.map((s) => (
          <div key={s.tag} className="bg-white border border-[#d6d3cb] rounded p-6">
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">{s.tag}</div>
            <h3 className="font-serif text-xl font-bold text-[#0f172a] mt-1">{s.title}</h3>
            <p className="text-sm text-[#475569] mt-2 leading-relaxed">{s.body}</p>
            <div className="mt-3 bg-[#f9f8f4] border border-[#e2e8f0] rounded px-4 py-2">
              <TexBlock tex={s.tex} />
            </div>
          </div>
        ))}
      </div>

      <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-5">
        <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
          STRICT PARQUET DATA CONTRACTS
        </div>
        <h3 className="font-serif text-lg font-bold text-[#0f172a] mt-1 mb-3">
          Polyglot Pipeline Hand-Off Schemas
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="bg-white border border-[#e2e8f0] rounded p-3">
            <div className="font-bold text-[#1d4e89]">02_downscaled_aquifer_panel.parquet</div>
            <div className="text-[#475569] mt-1">Python → Stata &amp; R (69,120 × 16). Enforces mascon mass conservation &lt; 10⁻⁹ mm.</div>
          </div>
          <div className="bg-white border border-[#e2e8f0] rounded p-3">
            <div className="font-bold text-[#9f1d35]">03_policy_compaction_iv.parquet</div>
            <div className="text-[#475569] mt-1">Stata 17 MP → R (12 × 9). Basin-level subsidy, crop-shock, and drought interaction elasticities.</div>
          </div>
          <div className="bg-white border border-[#e2e8f0] rounded p-3">
            <div className="font-bold text-[#6b3fa0]">04_ews_tipping_forecasts.parquet</div>
            <div className="text-[#475569] mt-1">R 4.5.2 → Atlas &amp; Figures (240 × 9). Rolling CSD trends, EWS lead times, and 90% credible intervals.</div>
          </div>
        </div>
      </div>
    </div>
  );
}
