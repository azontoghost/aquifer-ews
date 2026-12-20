import { useMemo, useState } from 'react';
import type { AquiferBundle, PaletteMode } from '../types';

interface SandboxViewProps {
  bundle: AquiferBundle;
  selectedBasinId: string;
  onSelectBasin: (id: string) => void;
  paletteMode: PaletteMode;
}

export function SandboxView({
  bundle,
  selectedBasinId,
  onSelectBasin,
  paletteMode,
}: SandboxViewProps) {
  const [subsidyCutPct, setSubsidyCutPct] = useState(50);
  const [droughtSpei, setDroughtSpei] = useState(-1.5);
  const [cropShockPct, setCropShockPct] = useState(10);
  const [marBoostPct, setMarBoostPct] = useState(20);

  const basin =
    bundle.aquifers.find((a) => a.aquifer_id === selectedBasinId) ?? bundle.aquifers[0];

  const sim = useMemo(() => {
    const betaSubVel =
      bundle.stata_summary.find((r) => r.outcome === 'subsidence_vel_mm_yr' && r.term === 'elec_subsidy_dummy')?.beta ?? 219.0;
    const betaIntVel =
      bundle.stata_summary.find((r) => r.outcome === 'subsidence_vel_mm_yr' && r.term === 'sub_x_drought')?.beta ?? 59.0;
    const betaCropVel =
      bundle.stata_summary.find((r) => r.outcome === 'subsidence_vel_mm_yr' && r.term === 'crop_price_shock')?.beta ?? 189.0;

    const isDrought = droughtSpei < -1.0 ? 1 : 0;
    const hasSubsidy = basin.subsidy_start_ym > 0 ? 1 : 0;
    const subRemain = hasSubsidy * (1 - subsidyCutPct / 100);

    const baselineVel = Math.max(5, basin.mean_sub_vel + isDrought * hasSubsidy * betaIntVel);
    const avoidedFromSub = hasSubsidy * (subsidyCutPct / 100) * (betaSubVel + isDrought * betaIntVel);
    const addedFromCrop = (cropShockPct / 100) * betaCropVel * 0.25;
    const avoidedFromMar = (marBoostPct / 100) * baselineVel * 0.45;

    const counterfactualVel = Math.max(0, baselineVel - avoidedFromSub + addedFromCrop - avoidedFromMar);
    const avoidedVel = baselineVel - counterfactualVel;
    const hazardDelta = -0.32 * (subsidyCutPct / 100) * hasSubsidy - 0.18 * (marBoostPct / 100) + 0.12 * (cropShockPct / 100) + 0.08 * isDrought * subRemain;
    const newHazard = Math.min(0.99, Math.max(0.02, basin.mean_hazard + hazardDelta));
    const gainedLeadMo = Math.max(0, (avoidedVel / Math.max(20, baselineVel)) * 18.0);

    return { baselineVel, counterfactualVel, avoidedVel, newHazard, gainedLeadMo };
  }, [bundle, basin, subsidyCutPct, droughtSpei, cropShockPct, marBoostPct]);

  const baseCol = paletteMode === 'okabe-ito' ? '#D55E00' : '#9f1d35';
  const cfCol = paletteMode === 'okabe-ito' ? '#009E73' : '#0f766e';

  return (
    <div className="space-y-6">
      <div className="bg-white border border-[#d6d3cb] rounded p-6">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#e2e8f0] pb-4 mb-6">
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#9a7332]">
              COUNTERFACTUAL POLICY SIMULATOR
            </div>
            <h2 className="font-serif text-xl font-bold text-[#0f172a]">
              Electricity Tariff Reform, Drought Stress &amp; Managed Aquifer Recharge
            </h2>
          </div>
          <select
            value={basin.aquifer_id}
            onChange={(e) => onSelectBasin(e.target.value)}
            className="px-3 py-1.5 text-sm bg-[#f9f8f4] border border-[#d6d3cb] rounded text-[#0f172a]"
          >
            {bundle.aquifers.map((a) => (
              <option key={a.aquifer_id} value={a.aquifer_id}>
                {a.aquifer_name} ({a.region_iso})
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div className="lg:col-span-5 space-y-5">
            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Flat-Rate Electricity Subsidy Phase-Out</span>
                <span className="font-bold text-[#1d4e89]">{subsidyCutPct}%</span>
              </div>
              <input type="range" min={0} max={100} value={subsidyCutPct} onChange={(e) => setSubsidyCutPct(Number(e.target.value))} className="w-full accent-[#1d4e89]" />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Meteorological Drought Intensity (SPEI)</span>
                <span className="font-bold text-[#9f1d35]">{droughtSpei.toFixed(1)}</span>
              </div>
              <input type="range" min={-2.5} max={1.0} step={0.1} value={droughtSpei} onChange={(e) => setDroughtSpei(Number(e.target.value))} className="w-full accent-[#9f1d35]" />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Water-Intensive Crop Price Boom</span>
                <span className="font-bold text-[#c86d2d]">+{cropShockPct}%</span>
              </div>
              <input type="range" min={0} max={40} value={cropShockPct} onChange={(e) => setCropShockPct(Number(e.target.value))} className="w-full accent-[#c86d2d]" />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Managed Aquifer Recharge (MAR) Offset</span>
                <span className="font-bold text-[#0f766e]">{marBoostPct}%</span>
              </div>
              <input type="range" min={0} max={60} value={marBoostPct} onChange={(e) => setMarBoostPct(Number(e.target.value))} className="w-full accent-[#0f766e]" />
            </div>
          </div>

          <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
              <div className="text-[11px] font-bold uppercase text-[#64748b]">Baseline Subsidence Rate</div>
              <div className="font-serif text-3xl font-bold mt-1" style={{ color: baseCol }}>
                {sim.baselineVel.toFixed(1)} <span className="text-sm font-normal">mm/yr</span>
              </div>
              <div className="text-xs text-[#475569] mt-1">Under current tariff &amp; drought stress</div>
            </div>

            <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
              <div className="text-[11px] font-bold uppercase text-[#64748b]">Counterfactual Rate</div>
              <div className="font-serif text-3xl font-bold mt-1" style={{ color: cfCol }}>
                {sim.counterfactualVel.toFixed(1)} <span className="text-sm font-normal">mm/yr</span>
              </div>
              <div className="text-xs text-[#475569] mt-1">
                Avoided: <strong className="text-[#0f766e]">{sim.avoidedVel.toFixed(1)} mm/yr</strong>
              </div>
            </div>

            <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
              <div className="text-[11px] font-bold uppercase text-[#64748b]">Post-Reform Compaction Hazard</div>
              <div className="font-serif text-3xl font-bold text-[#1d4e89] mt-1">
                {(100 * sim.newHazard).toFixed(1)}%
              </div>
              <div className="text-xs text-[#475569] mt-1">
                Baseline: {(100 * basin.mean_hazard).toFixed(1)}%
              </div>
            </div>

            <div className="bg-[#f9f8f4] border border-[#d6d3cb] rounded p-4">
              <div className="text-[11px] font-bold uppercase text-[#64748b]">Gained Intervention Window</div>
              <div className="font-serif text-3xl font-bold text-[#6b3fa0] mt-1">
                +{sim.gainedLeadMo.toFixed(1)} <span className="text-sm font-normal">months</span>
              </div>
              <div className="text-xs text-[#475569] mt-1">Additional time before h &lt; h*</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
